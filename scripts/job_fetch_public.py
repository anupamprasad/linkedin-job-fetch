#!/usr/bin/env python3
"""Daily job fetch from PUBLIC (logged-out) LinkedIn pages + iimjobs -> Slack. No login, no cookie.
Naukrigulf is not fetched here: it is behind bot protection, so it is covered by the Chrome skill only.
Env: SLACK_WEBHOOK_URL, DRY_RUN=1 (print instead of posting)."""
import datetime as dt
import json
import os
import random
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iimjobs as IIM  # noqa: E402
import scoring as S  # noqa: E402

BASE = "https://www.linkedin.com/jobs-guest/jobs/api/"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/124.0.0.0 Safari/537.36", "Accept-Language": "en-IN,en;q=0.9"}
MAX_AGE, MAX_DETAILS, TOP_N, MIN_SCORE, SEEN_DAYS, PAGES = 14, 6, 15, 50, 14, 1
MAX_IIM_DETAILS = 8
LI_BUDGET_S = 8 * 60  # LinkedIn backoffs are slow; leave time for iimjobs within the job timeout
# GitHub's shared IPs get HTTP 429 from LinkedIn's job-detail endpoint far more than from search.
# Search: up to 3 tries with 60s/120s backoff (it usually recovers). Detail pages: slower pacing and
# only 2 tries, so one block costs ~1 minute instead of ~3 per job.
SEARCH_TRY = {"attempts": 3, "pause": (8, 15)}
DETAIL_TRY = {"attempts": 2, "pause": (15, 25)}
START = time.monotonic()
STATE = Path(".state/seen.json")


class Blocked(Exception):
    pass


def tx(el):
    return el.get_text(" ", strip=True) if el else ""


def get(url, attempts=3, pause=(8, 15)):
    for attempt in range(attempts):
        if time.monotonic() - START > LI_BUDGET_S:
            raise Blocked("time budget used up by rate limiting")
        time.sleep(random.uniform(*pause))
        r = requests.get(url, headers=H, timeout=30)
        if r.status_code != 429 or attempt == attempts - 1:
            break
        wait = 60 * (attempt + 1)
        print(f"[warn] HTTP 429, backing off {wait}s (attempt {attempt + 1}/3)")
        time.sleep(wait)
    if r.status_code in (403, 429, 999) or "authwall" in r.url:
        raise Blocked(f"HTTP {r.status_code}")
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")


def parse_cards(soup, remote):
    out = {}
    for li in soup.select("li"):
        d = li.select_one("[data-entity-urn]")
        if not d:
            continue
        t = li.select_one("time")
        age = S.parse_age_days(tx(t))
        if t and t.get("datetime"):
            age = (dt.date.today() - dt.date.fromisoformat(t["datetime"])).days
        out[d["data-entity-urn"].split(":")[-1]] = {
            "title": tx(li.select_one(".base-search-card__title")),
            "company": tx(li.select_one(".base-search-card__subtitle")),
            "location": tx(li.select_one(".job-search-card__location")),
            "posted": tx(t) or "Not specified", "age": age, "remote": remote,
            "salary": tx(li.select_one(".job-search-card__salary-info")) or "Not disclosed"}
    return out


def search():
    cards = {}
    for s in S.PROFILE["searches"]:
        for p in range(PAGES):
            url = (f"{BASE}seeMoreJobPostings/search?keywords={quote_plus(s['keywords'])}"
                   f"&location={quote_plus(s['location'])}&f_TPR=r1209600&start={p * 10}"
                   + ("&f_WT=2" if s.get("remote") else ""))
            found = parse_cards(get(url, **SEARCH_TRY), bool(s.get("remote")))
            print(f"[info] {s['keywords']} / {s['location']} remote={s.get('remote')} page {p + 1}: {len(found)}")
            for k, v in found.items():
                cards.setdefault(k, v)
            if len(found) < 10:
                break
    return cards


def load_seen():
    try:
        d = json.loads(STATE.read_text())
    except Exception:
        return {}
    cut = (dt.date.today() - dt.timedelta(days=SEEN_DAYS)).isoformat()
    return {k: v for k, v in d.items() if v >= cut}


def post(hook, text):
    r = requests.post(hook, json={"text": text}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"Slack webhook failed: {r.status_code} {r.text[:200]}")


def main():
    hook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    dry = os.environ.get("DRY_RUN", "0") == "1"
    if not hook and not dry:
        sys.exit("SLACK_WEBHOOK_URL is empty: add it under Settings > Secrets > Actions")
    seen, today = load_seen(), dt.date.today().isoformat()
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    date_str = dt.datetime.now(ist).strftime("%a, %d %b %Y")
    cards, old, scored, unopened, blocked, li_blocked = {}, 0, [], [], None, None
    try:
        cards = search()
        cand = []
        for jid, c in cards.items():
            if c["age"] is not None and c["age"] > MAX_AGE:
                old += 1
            elif jid not in seen:
                loc = {"location": c["location"], "work_mode": "Remote" if c["remote"] else "", "title": c["title"]}
                cand.append((S.title_score(c["title"]) + S.location_score(loc), jid))
        cand.sort(reverse=True)
        print(f"[info] cards={len(cards)} skipped_old={old} to_open={min(len(cand), MAX_DETAILS)}")
        for _, jid in cand[:MAX_DETAILS]:
            c = cards[jid]
            if blocked:
                unopened.append(jid)
                continue
            try:
                soup = get(f"{BASE}jobPosting/{jid}", **DETAIL_TRY)
            except Blocked as e:  # keep what we have instead of discarding the whole run
                blocked = str(e)
                print(f"[warn] job pages blocked ({e}); posting {len(scored)} scored + card-only links")
                unopened.append(jid)
                continue
            except requests.HTTPError as e:
                print(f"[warn] {jid}: {e}")
                continue
            desc = tx(soup.select_one(".show-more-less-html__markup"))
            label, lo, hi = S.parse_experience(desc)
            sal = c["salary"] if c["salary"] != "Not disclosed" else S.parse_salary(desc)
            j = {"id": jid, "url": f"https://www.linkedin.com/jobs/view/{jid}/", "title": c["title"],
                 "company": c["company"], "location": c["location"],
                 "work_mode": "Remote" if c["remote"] or "remote" in c["location"].lower() else "",
                 "posted": c["posted"], "age_days": c["age"], "description": desc, "experience": label,
                 "exp_min": lo, "exp_max": hi, "salary": sal}
            j.update(S.score_job(j))
            scored.append(j)
            seen[jid] = today
    except Blocked as e:  # LinkedIn search itself blocked: still try iimjobs
        li_blocked = str(e)
        print(f"[warn] LinkedIn search blocked ({e}); continuing with iimjobs")
    iim_n = 0
    try:  # iimjobs is independent: a LinkedIn block must not stop it, and vice versa
        iim = IIM.search()
        iim_n = len(iim)
        cand = []
        for jid, j in iim.items():
            if j["age_days"] is not None and j["age_days"] > MAX_AGE:
                old += 1
            elif jid not in seen:
                cand.append((S.title_score(j["title"]) + S.location_score(j)
                             + S.experience_score(j, S.PROFILE["years_experience"]), jid))
        cand.sort(reverse=True)
        print(f"[info] iimjobs cards={iim_n} to_open={min(len(cand), MAX_IIM_DETAILS)}")
        for _, jid in cand[:MAX_IIM_DETAILS]:
            try:
                j = IIM.detail(jid)
            except (requests.RequestException, ValueError) as e:
                print(f"[warn] iimjobs {jid}: {e}")
                j = iim[jid]  # fall back to card data (tags as skills)
            j.update(S.score_job(j))
            scored.append(j)
            seen[jid] = today
    except (requests.RequestException, ValueError) as e:
        print(f"[warn] iimjobs skipped: {e}")
    if li_blocked and not scored:
        msg = (f":warning: *Job fetch blocked*: LinkedIn rate-limited this runner ({li_blocked}) and iimjobs "
               "returned nothing usable. It will retry tomorrow.")
        print(msg)
        if hook and not dry:
            post(hook, msg)
        sys.exit(2)
    top = sorted([j for j in scored if j["score"] >= MIN_SCORE],
                 key=lambda j: (-j["score"], not j["local_or_remote"]))[:TOP_N]
    if top:
        msg = S.format_slack(top, date_str, len(cards) + iim_n, old)
    elif not unopened:
        msg = (f":briefcase: *Job Matches — {date_str}*\nNo new matching jobs in the last 2 weeks "
               f"(scanned {len(cards) + iim_n} on LinkedIn + iimjobs, skipped {old} older).")
    else:
        msg = f":briefcase: *Job Matches — {date_str}*"
    if unopened:
        lines = ["", f":warning: _LinkedIn rate-limited job pages ({blocked}), so these {len(unopened)} likely "
                     "matches (by title + location) are not scored yet:_"]
        for jid in unopened:
            c = cards[jid]
            lines.append(f"• <https://www.linkedin.com/jobs/view/{jid}/|{S.esc(c['title'])}> · "
                         f"{S.esc(c['company'] or 'Not specified')} · {S.esc(c['location'] or 'Not specified')} · "
                         f"{S.esc(c['posted'])}")
        msg += "\n".join(lines)
    if li_blocked:
        msg += f"\n:warning: _LinkedIn search was rate-limited today ({li_blocked}); only iimjobs results are shown._"
    if dry:
        print("----- DRY RUN: message not sent -----\n" + msg)
        return
    post(hook, msg)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(seen))
    print(f"[done] posted {len(top)} jobs")


if __name__ == "__main__":
    main()
