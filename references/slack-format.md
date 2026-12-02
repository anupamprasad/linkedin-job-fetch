# Slack Alert Format

The Slack connector's `slack_send_message` takes **standard Markdown**: `**bold**`, `_italic_`, `[text](url)`, `>` quotes, `---` rules, emoji shortcodes. Do NOT use Slack-native `*bold*` or `<url|text>` here.

Send ONE message so there is a single notification. If it would exceed ~3,500 characters, post the header + top 5 as the main message and the rest as a thread reply (`thread_ts`).

## Template

```
:briefcase: **LinkedIn Job Matches — {Day, DD Mon YYYY}**
Found **{N}** relevant jobs · sorted by profile match

---

**1. {Job Title}**  {match_emoji} **{Match}% · {label}**
:office: {Company}
:round_pushpin: {Location} ({Remote/Hybrid/On-site})
:hourglass_flowing_sand: Experience: {e.g. 3–5 yrs}
:moneybag: Salary: {range or "Not disclosed"}
:bulb: _{one-line match reason}_
:clock3: Posted {x hours ago}
:link: [View & apply on LinkedIn]({job_url})

---

**2. {Job Title}** ...

---
_Match % is an estimate from your LinkedIn profile vs. the job description. Source: LinkedIn Jobs · {HH:MM IST}_
```

## Formatting rules
- Best match first; number the jobs.
- One field per line, same order every time, so the eye can scan down.
- Only the job title and match are bold; the link is always the last line of a block.
- Salary in the units LinkedIn shows (₹ LPA, $/year). No conversion, no estimates.
- Missing field → `Not specified` (salary → `Not disclosed`). Never drop the line.
- Link text is descriptive, never a bare long URL; strip tracking parameters.
- Max 10 jobs; one message plus at most one thread reply.
- Only jobs posted within the last 2 weeks appear. Noida/Remote jobs rank first among equal matches.
- Footer may add: `Skipped {k} jobs older than 2 weeks.`
- Match emoji/label: 85–100 :large_green_circle: Strong · 70–84 :large_yellow_circle: Good · 50–69 :large_orange_circle: Partial.
