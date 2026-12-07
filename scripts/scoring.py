"""Pure functions for parsing, scoring and Slack formatting.

No browser or network code lives here, so everything is unit-testable.
Scoring follows references/match-scoring.md:
skills 45, title 20, location 20, experience 10, industry 5, minus gap penalties.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))

UNIT_DAYS = {"minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}
AGE_RE = r"(\d+)\s+(minute|hour|day|week|month|year)s?\s+ago"
CUT_MARKERS = ("Job search smarter with Premium", "Job search faster with Premium",
               "Set alert for similar jobs", "About the company", "Looking for talent?")
NCR = r"gurugram|gurgaon|delhi|ghaziabad|faridabad|\bncr\b"


# ---------- parsing ----------
def parse_age_days(text):
    m = re.search(AGE_RE, text or "", re.I)
    return int(m.group(1)) * UNIT_DAYS[m.group(2).lower()] if m else None


def posted_label(text):
    m = re.search(r"((?:Reposted\s+)?\d+\s+(?:minute|hour|day|week|month|year)s?\s+ago)", text or "", re.I)
    return m.group(1) if m else "Not specified"


def parse_experience(text):
    """Return (label, min_years, max_years)."""
    t = text or ""
    rng = re.search(r"(\d{1,2})\s*\+?\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years|yrs|year)", t, re.I)
    if rng and int(rng.group(1)) <= int(rng.group(2)) < 40:
        a, b = int(rng.group(1)), int(rng.group(2))
        return f"{a}–{b} yrs", a, b
    singles = [int(x) for x in re.findall(r"(\d{1,2})\s*\+\s*(?:years|yrs|year)", t, re.I)]
    singles += [int(x) for x in re.findall(
        r"(?:minimum of|at least|min\.?)\s*(\d{1,2})\s*\+?\s*(?:years|yrs|year)", t, re.I)]
    singles = [s for s in singles if s < 40]
    if singles:
        m = max(singles)
        return f"{m}+ yrs", m, None
    return "Not specified", None, None


def _salary_ok(s):
    digits = len(re.sub(r"\D", "", s))
    return digits >= 4 or bool(re.search(r"LPA|lakh|\bL\b|\dL\b|\dK\b|\dM\b|Cr", s, re.I))


def parse_salary(text):
    t = text or ""
    m = re.search(r"\d+(?:\.\d+)?[MKL]?\s*INR/yr(?:\s*-\s*\d+(?:\.\d+)?[MKL]?\s*INR/yr)?", t)
    if m:
        return m.group(0).replace(" - ", " – ")
    cur = r"(?:₹|Rs\.?\s?|INR\s?|\$|USD\s?)"
    num = r"\d[\d,.]*\s?(?:LPA|lpa|lakhs?|L|K|M|Cr|crores?)?"
    m = re.search(cur + r"\s?" + num + r"(?:\s?(?:-|–|—|to)\s?" + cur + r"?\s?" + num + r")?"
                  r"(?:\s?(?:per year|/yr|per annum|a year|per month|/month|p\.a\.))?", t)
    if m and _salary_ok(m.group(0)):
        return m.group(0).strip()
    return "Not disclosed"


def parse_detail(body_text, page_title):
    """Parse a LinkedIn /jobs/view/<id>/ page (innerText + document.title)."""
    body = body_text or ""
    t = re.sub(r"^\(\d+\)\s*", "", page_title or "")
    parts = [p.strip() for p in t.split("|")]
    title = company = ""
    if len(parts) >= 3 and parts[-1].lower() == "linkedin":
        title, company = parts[0], " | ".join(parts[1:-1])
    idx = body.find("About the job")
    head = body[:idx] if idx >= 0 else body[:1500]
    desc = body[idx + len("About the job"):] if idx >= 0 else ""
    for marker in CUT_MARKERS:
        k = desc.find(marker)
        if k >= 0:
            desc = desc[:k]
    desc = desc[:7000]
    location, mode, age_text = "", "", ""
    m = re.search(r"^(?P<loc>[^\n·]+?)\s*·\s*(?P<rest>(?:Reposted\s+)?\d+\s+\w+\s+ago)", head, re.M)
    if m:
        location, age_text = m.group("loc").strip(), m.group("rest")
        mm = re.search(r"\b(Remote|Hybrid|On-site)\b", head[m.end(): m.end() + 400])
        mode = mm.group(1) if mm else ""
    exp_label, exp_min, exp_max = parse_experience(desc)
    return {"title": title, "company": company, "location": location, "work_mode": mode,
            "posted": posted_label(age_text), "age_days": parse_age_days(age_text),
            "description": desc, "experience": exp_label, "exp_min": exp_min, "exp_max": exp_max,
            "salary": parse_salary(head + "\n" + desc)}


# ---------- scoring ----------
def title_score(title):
    t = (title or "").lower()
    if re.search(r"technical (program|project) manager|\btpm\b|delivery manager|delivery lead|technical delivery", t):
        s = 20
    elif re.search(r"program(me)? manager|project manager|scrum master|engineering manager|engineering project", t):
        s = 14
    elif re.search(r"product manager|product owner", t):
        s = 10
    else:
        s = 3
    if re.search(r"\b(associate|junior|jr|intern|trainee)\b", t):
        s = max(0, s - 8)
    return s


def location_score(job):
    t = f"{job.get('location', '')} {job.get('work_mode', '')} {job.get('title', '')}".lower()
    if "remote" in t or re.search(r"noida", t):
        return 20
    if re.search(NCR, t):
        return 12
    return 0


def experience_score(job, years):
    lo, hi = job.get("exp_min"), job.get("exp_max")
    if lo is None and hi is None:
        return 6
    if lo is not None and lo > years + 2:
        return 3
    if hi is not None and hi <= 5:
        return 0
    if hi is not None and hi <= 8:
        return 6
    return 10


def score_job(job, profile=PROFILE):
    text = f"{job.get('title', '')}\n{job.get('description', '')}".lower()
    matched = [n for n, pats in profile["skill_groups"].items() if any(re.search(p, text) for p in pats)]
    skills = round(45 * min(1, len(matched) / profile["skills_target_hits"]))
    title = title_score(job.get("title"))
    loc = location_score(job)
    exp = experience_score(job, profile["years_experience"])
    ind = 5 if re.search(profile["industry_pattern"], text) else 2
    gaps, penalty = [], 0
    for g in profile["gap_patterns"]:
        if re.search(g["pattern"], text):
            gaps.append(g["label"]); penalty += g["penalty"]
    if job.get("exp_max") is not None and job["exp_max"] <= 5:
        gaps.append("role is junior for your experience"); penalty += 15
    total = max(0, min(100, skills + title + loc + exp + ind - min(25, penalty)))
    strong = ", ".join(matched[:3]) if matched else "few skill overlaps"
    reason = f"Strong on {strong}" + (f"; gaps: {', '.join(gaps)}" if gaps else "")
    return {"score": total, "reason": reason, "gaps": gaps, "matched": matched,
            "local_or_remote": loc == 20}


def label_for(score):
    if score >= 85:
        return ":large_green_circle:", "Strong match"
    if score >= 70:
        return ":large_yellow_circle:", "Good match"
    return ":large_orange_circle:", "Partial match"


# ---------- Slack (incoming webhook => Slack mrkdwn) ----------
def esc(s):
    return html.escape(str(s), quote=False)


def format_slack(jobs, date_str, scanned, skipped_old):
    jobs = sorted(jobs, key=lambda j: (-j["score"], not j["local_or_remote"], j.get("age_days") or 99))
    sources = sorted({j.get("source", "LinkedIn") for j in jobs})
    title = "LinkedIn Job Matches" if sources == ["LinkedIn"] else "Job Matches"
    counts = " · ".join(f"{src} {sum(1 for j in jobs if j.get('source', 'LinkedIn') == src)}" for src in sources)
    out = [f":briefcase: *{title} — {date_str}*",
           f"Found *{len(jobs)}* relevant jobs for *{esc(PROFILE['name'])}* ({counts}) · sorted by profile match", ""]
    bar = "━━━━━━━━━━━━━━━━━━━━"
    for i, j in enumerate(jobs, 1):
        emoji, label = label_for(j["score"])
        src = j.get("source", "LinkedIn")
        loc = esc(j["location"] or "Not specified") + (f" ({esc(j['work_mode'])})" if j.get("work_mode") else "")
        out += [bar, "",
                f"*{i}. {esc(j['title'])}*  {emoji} *{j['score']}% · {label}*",
                f":globe_with_meridians: {esc(src)}",
                f":office: {esc(j['company'] or 'Not specified')}",
                f":round_pushpin: {loc}",
                f":hourglass_flowing_sand: Experience: {esc(j['experience'])}",
                f":moneybag: Salary: {esc(j['salary'])}",
                f":bulb: _{esc(j['reason'])}_",
                f":clock3: {esc(j['posted'])}",
                f":link: <{j['url']}|View & apply on {esc(src)}>", ""]
    out += [bar,
            f"_Match % is an estimate from your profile vs. the job text. Scanned {scanned} jobs, "
            f"skipped {skipped_old} older than 2 weeks. Sources: {', '.join(sources)}._"]
    return "\n".join(out)
