#!/usr/bin/env python3
"""Daily LinkedIn job fetch -> Slack #job-alert.

Env: LI_AT (LinkedIn session cookie), SLACK_WEBHOOK_URL, DRY_RUN=1 (print instead of posting).
Read-only: it only loads pages and reads text. ~16 page loads per run with random delays.
"""
import datetime as dt
import json
import os
import random
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

import requests
from playwright.sync_api import Error as PWError
from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scoring as S  # noqa: E402

MAX_AGE_DAYS, MAX_DETAILS, TOP_N, MIN_SCORE, SEEN_DAYS = 14, 12, 10, 50, 14
STATE = Path(".state/seen.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
BLOCKED = ("/login", "/checkpoint", "/authwall", "/uas/")

SCROLL_JS = """() => {
  const els=[...document.querySelectorAll('div,ul,section')]
    .filter(e=>e.scrollHeight>e.clientHeight+200 && getComputedStyle(e).overflowY!='visible');
  els.forEach(e=>e.scrollTo(0,e.scrollHeight)); return els.length; }"""
CARD_JS = """() => { const seen={}, out=[];
  document.querySelectorAll('[componentkey^="job-card-component-ref-"]').forEach(c=>{
    const id=c.getAttribute('componentkey').replace('job-card-component-ref-','');
    if(seen[id]) return; seen[id]=1; out.push({id:id, text:(c.innerText||'')}); });
  return out; }"""


class SessionExpired(Exception):
    pass


def pause(a=3.0, b=6.0):
    time.sleep(random.uniform(a, b))


def guard(page):
    if any(x in page.url for x in BLOCKED):
        raise SessionExpired(page.url)


def diag(page):
    """Safe one-line location report for public logs: path + title only (no query, no page text)."""
    try:
        u = urlsplit(page.url)
        return f"url={u.scheme}://{u.netloc}{u.path} title={page.title()!r}"
    except Exception:
        return "url=<unavailable>"


def clean_cookie(raw):
    v = (raw or "").strip().strip("\"'").strip()
    if v.lower().startswith("li_at="):
        v = v[6:]
    return "".join(v.split())


def stop(webhook, dry, msg, code):
    print(msg)
    if webhook and not dry:
        try:
            post_slack(webhook, msg)
        except Exception as e:  # never mask the original problem
            print(f"[warn] could not notify Slack: {e}")
    sys.exit(code)


def load_seen():
    try:
        data = json.loads(STATE.read_text())
    except Exception:
        return {}
    cutoff = (dt.date.today() - dt.timedelta(days=SEEN_DAYS)).isoformat()
    return {k: v for k, v in data.items() if v >= cutoff}


def save_seen(seen):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(seen))


def search_url(s):
    u = (f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(s['keywords'])}"
         f"&location={quote_plus(s['location'])}&f_TPR=r1209600&sortBy=DD")
    return u + ("&f_WT=2" if s.get("remote") else "")


def collect_cards(page):
    cards = {}
    for s in S.PROFILE["searches"]:
        page.goto(search_url(s), wait_until="domcontentloaded", timeout=45000)
        guard(page)
        try:
            page.wait_for_selector('[componentkey^="job-card-component-ref-"]', timeout=20000)
        except PWTimeout:
            print(f"[warn] no cards for {s}")
            continue
        for _ in range(3):
            page.evaluate(SCROLL_JS)
            page.wait_for_timeout(int(random.uniform(1800, 3000)))
        found = page.evaluate(CARD_JS)
        print(f"[info] search '{s['keywords']}' / {s['location']} remote={s.get('remote')}: {len(found)} cards")
        for c in found:
            cards.setdefault(c["id"], c["text"])
        pause()
    return cards


def post_slack(webhook, text):
    r = requests.post(webhook, json={"text": text}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"Slack webhook failed: {r.status_code} {r.text[:200]}")


def main():
    li_at = clean_cookie(os.environ.get("LI_AT", ""))
    webhook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    dry = os.environ.get("DRY_RUN", "0") == "1"
    if not li_at:
        sys.exit("LI_AT is empty: add the repository secret named LINKEDIN_LI_AT (Settings > Secrets > Actions)")
    if not webhook and not dry:
        sys.exit("SLACK_WEBHOOK_URL secret is missing")

    seen = load_seen()
    today = dt.date.today().isoformat()
    date_str = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%a, %d %b %Y")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(user_agent=UA, locale="en-IN", timezone_id="Asia/Kolkata",
                                  viewport={"width": 1366, "height": 900})
        ctx.add_cookies([{"name": "li_at", "value": li_at, "domain": ".linkedin.com",
                          "path": "/", "httpOnly": True, "secure": True}])
        page = ctx.new_page()
        try:
            print("[step] login check")
            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=45000)
            guard(page)
            print(f"[ok] signed in: {diag(page)}")
            cards = collect_cards(page)

            skipped_old, cand = 0, []
            for jid, text in cards.items():
                age = S.parse_age_days(text)
                if age is not None and age > MAX_AGE_DAYS:
                    skipped_old += 1
                    continue
                if jid in seen:
                    continue
                title = text.strip().split("\n")[0].replace("(Verified job)", "").strip()
                low = text.lower()
                prelim = S.title_score(title) + (20 if ("remote" in low or "noida" in low) else 0)
                cand.append((prelim, jid, text))
            cand.sort(reverse=True)
            print(f"[info] cards={len(cards)} skipped_old={skipped_old} to_open={min(len(cand), MAX_DETAILS)}")

            scored = []
            for _, jid, card_text in cand[:MAX_DETAILS]:
                page.goto(f"https://www.linkedin.com/jobs/view/{jid}/", wait_until="domcontentloaded",
                          timeout=45000)
                guard(page)
                try:
                    page.wait_for_selector("text=About the job", timeout=15000)
                except PWTimeout:
                    print(f"[warn] details not loaded for {jid}")
                    pause()
                    continue
                d = S.parse_detail(page.inner_text("body"), page.title())
                seen[jid] = today
                if d["age_days"] is not None and d["age_days"] > MAX_AGE_DAYS:
                    skipped_old += 1
                    continue
                if d["salary"] == "Not disclosed":
                    d["salary"] = S.parse_salary(card_text)
                d.update(S.score_job(d))
                d["id"], d["url"] = jid, f"https://www.linkedin.com/jobs/view/{jid}/"
                scored.append(d)
                pause()
        except SessionExpired as e:
            stop(webhook, dry, ":warning: *LinkedIn job fetch stopped:* LinkedIn asked for login/verification "
                 f"({e}). Refresh the `LINKEDIN_LI_AT` secret, then re-run the workflow.", 2)
        except PWError as e:
            first = (str(e).strip().splitlines() or ["unknown error"])[0][:200]
            if "ERR_TOO_MANY_REDIRECTS" in first or "ERR_TOO_MANY_RETRIES" in first:
                stop(webhook, dry, ":warning: *LinkedIn job fetch stopped:* LinkedIn rejected the session cookie "
                     "(redirect loop). The `LINKEDIN_LI_AT` value is expired, wrong, or blocked for this "
                     f"runner. Replace the secret and re-run. [{first}]", 2)
            stop(webhook, dry, f":x: *LinkedIn job fetch failed:* {first} | {diag(page)}", 1)
        finally:
            browser.close()

    top = sorted([j for j in scored if j["score"] >= MIN_SCORE],
                 key=lambda j: (-j["score"], not j["local_or_remote"]))[:TOP_N]
    if top:
        msg = S.format_slack(top, date_str, len(cards), skipped_old)
    else:
        msg = (f":briefcase: *LinkedIn Job Matches — {date_str}*\n"
               f"No new matching jobs in the last 2 weeks (scanned {len(cards)}, skipped {skipped_old} old).")
    if dry:
        print("----- DRY RUN: message not sent -----\n" + msg)
    else:
        post_slack(webhook, msg)
        save_seen(seen)
        print(f"[done] posted {len(top)} jobs")


if __name__ == "__main__":
    main()
