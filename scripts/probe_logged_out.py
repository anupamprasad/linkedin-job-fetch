#!/usr/bin/env python3
"""Probe: can a GitHub runner read LinkedIn's PUBLIC (logged-out) job search?

No cookies, no secrets, no Slack. Two requests only. Prints status codes, counts and URL paths
(no page text), then one VERDICT line. Always exits 0 so the log is easy to read.
"""
import re
import sys
from urllib.parse import quote_plus, urlsplit

import requests

KW, LOC = "Technical Program Manager", "Noida, Uttar Pradesh, India"
PUBLIC = (f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(KW)}"
          f"&location={quote_plus(LOC)}&f_TPR=r1209600&sortBy=DD")
GUEST = ("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
         f"?keywords={quote_plus(KW)}&location={quote_plus(LOC)}&f_TPR=r1209600&start=0")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
CARD_PATTERNS = [r'data-entity-urn="urn:li:jobPosting:\d+"', r'/jobs/view/[^"?\s]*?\d{8,}', r"base-search-card"]


def count_jobs(html):
    ids = set(re.findall(r"urn:li:jobPosting:(\d+)", html)) | set(re.findall(r"/jobs/view/[^\"?\s]*?(\d{8,})", html))
    return len(ids)


def path_of(url):
    u = urlsplit(url)
    return f"{u.netloc}{u.path}"


def probe_http():
    r = requests.get(GUEST, headers={"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"},
                     timeout=30, allow_redirects=True)
    n = count_jobs(r.text)
    print(f"[http-guest] status={r.status_code} final={path_of(r.url)} bytes={len(r.text)} jobs={n}")
    return r.status_code, n


def probe_browser():
    from playwright.sync_api import Error as PWError
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(user_agent=UA, locale="en-IN", timezone_id="Asia/Kolkata")
        page = ctx.new_page()
        try:
            resp = page.goto(PUBLIC, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4000)
            html = page.content()
            n = count_jobs(html)
            wall = bool(re.search(r"authwall|checkpoint|/login", page.url)) or "Sign in to view" in html[:20000]
            print(f"[browser-public] status={resp.status if resp else None} final={path_of(page.url)} "
                  f"title={page.title()!r} jobs={n} authwall={wall}")
            return (resp.status if resp else 0), n, wall
        except PWError as e:
            first = (str(e).strip().splitlines() or ["error"])[0][:160]
            print(f"[browser-public] ERROR {first}")
            return 0, 0, True
        finally:
            b.close()


def verdict(http_status, http_jobs, br_status, br_jobs, wall):
    if (http_jobs > 0 and http_status == 200) or (br_jobs > 0 and not wall):
        return "PASS: logged-out job search is readable from this runner"
    if http_status in (429, 999) or br_status in (429, 999):
        return f"BLOCKED: rate-limited/blocked (http={http_status}, browser={br_status})"
    if wall:
        return "BLOCKED: LinkedIn redirected to a login/authwall page"
    return f"INCONCLUSIVE: no jobs found (http={http_status}, browser={br_status})"


if __name__ == "__main__":
    try:
        hs, hj = probe_http()
    except Exception as e:
        print(f"[http-guest] ERROR {type(e).__name__}: {str(e)[:120]}")
        hs, hj = 0, 0
    bs, bj, wall = probe_browser()
    print("VERDICT:", verdict(hs, hj, bs, bj, wall))
    sys.exit(0)
