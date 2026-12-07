"""iimjobs.com fetcher: public JSON endpoints the site itself uses (no login, no cookie).

search : https://gladiator.iimjobs.com/job/search?query=<q>&page=0&posting=15   (posting=15 -> last 15 days)
detail : https://gladiator.iimjobs.com/job/detail?jobcode=<id>                 (full description in introText)
Salary fields (minSal/maxSal) are in lakhs per annum; hideSal=1 means hidden.
"""
import datetime as dt
import html
import random
import re
import time
from urllib.parse import quote_plus

import requests

API = "https://gladiator.iimjobs.com/job/"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/124.0.0.0 Safari/537.36",
     "Accept": "application/json", "Origin": "https://www.iimjobs.com", "Referer": "https://www.iimjobs.com/"}
QUERIES = ("Technical Program Manager", "Delivery Manager")


def _get(url, sleep=(2, 4)):
    for attempt in range(3):
        time.sleep(random.uniform(*sleep))
        r = requests.get(url, headers=H, timeout=30)
        if r.status_code < 500 and r.status_code != 429:
            break
        srv = r.headers.get("server", "?")
        print(f"[warn] iimjobs HTTP {r.status_code} (server={srv}, cf-ray={r.headers.get('cf-ray', '-')}), "
              f"attempt {attempt + 1}/3")
        if attempt < 2:
            time.sleep(15 * (attempt + 1))
    r.raise_for_status()
    return r.json()


def _strip(s):
    s = re.sub(r"<(br|/p|/li|/div)[^>]*>", "\n", s or "", flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def _age_days(ms):
    if not ms:
        return None
    return (dt.date.today() - dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date()).days


def _posted(age):
    if age is None:
        return "Not specified"
    if age == 0:
        return "Today"
    if age < 7:
        return f"{age} day{'s' if age > 1 else ''} ago"
    return f"{age // 7} week{'s' if age >= 14 else ''} ago"


def to_job(x, description=""):
    """Map an iimjobs record (search or detail) to the pipeline's job dict (scoring.score_job input)."""
    age = _age_days(x.get("createdTime"))
    lo, hi = x.get("min"), x.get("max")
    exp = f"{lo}–{hi} yrs" if lo is not None and hi is not None else "Not specified"
    sal = (f"₹{x['minSal']}–{x['maxSal']} LPA" if not x.get("hideSal") and x.get("maxSal") else "Not disclosed")
    locs = ", ".join(l.get("name", "") for l in (x.get("location") or x.get("locations") or []) if isinstance(l, dict) and l.get("name"))
    tags = ", ".join(t.get("name", "") for t in x.get("tags") or [] if isinstance(t, dict) and t.get("name"))
    company = ((x.get("companyData") or {}).get("companyName") or "").strip()
    title = (x.get("jobdesignation") or x.get("title") or "").strip()
    return {"id": f"iim:{x['id']}", "source": "iimjobs",
            "url": (x.get("jobDetailUrl") or f"https://www.iimjobs.com/j/{x['id']}").split("?")[0],
            "title": title, "company": company, "location": locs,
            "work_mode": "Remote" if x.get("workFromHome") else "",
            "posted": _posted(age), "age_days": age,
            "description": f"{tags}\n{description}".strip(), "experience": exp, "exp_min": lo, "exp_max": hi,
            "salary": sal}


def search(queries=QUERIES, get=None):
    """Return {iim:<id>: job} for the last ~15 days across the queries."""
    get = get or _get
    out = {}
    for q in queries:
        try:
            data = get(f"{API}search?query={quote_plus(q)}&page=0&posting=15&industry=")
        except (requests.RequestException, ValueError) as e:  # one query failing must not drop the others
            print(f"[warn] iimjobs '{q}' failed: {e}")
            continue
        rows = data.get("data") or []
        print(f"[info] iimjobs '{q}': {len(rows)} cards")
        for x in rows:
            if not isinstance(x, dict) or "id" not in x:
                continue
            out.setdefault(f"iim:{x['id']}", to_job(x))
    return out


def detail(job_id, get=None):
    """Full job (with description) for 'iim:<id>' or '<id>'."""
    get = get or _get
    jid = str(job_id).split(":")[-1]
    x = (get(f"{API}detail?jobcode={jid}") or {}).get("data") or {}
    if isinstance(x, list):
        x = x[0] if x else {}
    x.setdefault("id", jid)
    return to_job(x, _strip(x.get("introText", "")))
