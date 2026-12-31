# Slack Alert Format

The Slack connector's `slack_send_message` takes **standard Markdown**: `**bold**`, `_italic_`, `[text](url)`, `>` quotes, `---` rules, emoji shortcodes. Do NOT use Slack-native `*bold*` or `<url|text>` here.

Send ONE message covering all four portals, so there is a single notification. If it would exceed ~3,500 characters, post the header, the apply summary and the top 5 as the main message and the rest as a thread reply (`thread_ts`).

## Template

```
:briefcase: **Job Matches — {Day, DD Mon YYYY}**
Found **{N}** relevant jobs across LinkedIn ({a}), Naukri.com ({n}), Naukrigulf ({b}), iimjobs ({c}) · sorted by profile match
:rocket: **Applied to {k} jobs** — LinkedIn {x} · Naukri.com {w} · Naukrigulf {y} · iimjobs {z}{ · :pencil2: {m} need your input}

---

**1. {Job Title}**  {match_emoji} **{Match}% · {label}**
:globe_with_meridians: {Portal}
:office: {Company}
:round_pushpin: {Location} ({Remote/Hybrid/On-site})
:hourglass_flowing_sand: Experience: {e.g. 10–15 yrs}
:moneybag: Salary: {range or "Not disclosed"}
:bulb: _{one-line match reason}_
:clock3: Posted {x hours ago}
{status_emoji} **{Status}**
:link: [View on {Portal}]({job_url})

---

**2. {Job Title}** ...

---

:mega: **From your LinkedIn feed — {f} hiring posts**

**F1. {Role}** · {Company}  {match_emoji} **{Match}%**
:round_pushpin: {Location} · :hourglass_flowing_sand: {Experience}
:bust_in_silhouette: Posted by {Author}, {headline ≤ 60 chars} · {x days ago}
:envelope_with_arrow: How to apply: {LinkedIn job / link in post / email or DM in post / comment}
:link: [View post on LinkedIn]({post_url})

**F2. ...**

---
_Match % is an estimate from your profile vs. the job description. Scanned {s} jobs, skipped {o} older than 2 weeks. {Portal skipped: reason.} Sources: LinkedIn, Naukri.com, Naukrigulf, iimjobs · {HH:MM IST}_
```

## Feed-posts section
- After the numbered jobs, before the footer. Omit it entirely when there are no feed posts.
- Max 10 posts, numbered F1, F2… best match first. No application-status line (posts are never auto-applied).
- **Never copy an email address or phone number from a post into Slack**; say "email in post" and link the post.
- If the message gets long, the feed section is what moves to the thread reply first.
- Header line of the message also counts posts: `… iimjobs ({c}) · {f} hiring posts from your feed`.

## Application status line

| Tracker status | Line shown |
|---|---|
| `applied` | `:white_check_mark: **Applied** (Easy Apply)` on LinkedIn, `:white_check_mark: **Applied**` elsewhere |
| `already_applied` | `:ballot_box_with_check: **Already applied earlier**` |
| `needs_input` | `:pencil2: **Not applied — needs your input:** {short question}` |
| `external_apply` | `:arrow_upper_right: **Apply on company site**` |
| `below_threshold` | `:heavy_minus_sign: **Not applied (below 50%)**` |
| `skipped_cap` / `skipped_by_user` | `:heavy_minus_sign: **Not applied (skipped)**` |
| `failed` | `:x: **Apply failed:** {short note}` |

## Formatting rules
- Best match first; number the jobs. Jobs from all portals in one list.
- One field per line, same order every time, so the eye can scan down. Status is always the line just above the link.
- Only the job title, match and status are bold; the link is always the last line of a block.
- Salary in the units the portal shows (₹ LPA, AED/month, $/year). No conversion, no estimates.
- Missing field → `Not specified` (salary → `Not disclosed`). Never drop the line.
- Link text is descriptive (`View on LinkedIn` / `View on Naukri.com` / `View on Naukrigulf` / `View on iimjobs`), never a bare long URL; strip tracking parameters.
- Max 15 jobs in full; one message plus at most one thread reply. If more than 15 jobs were applied to or need input, list the rest in the thread reply, one line each: `{Title} · {Company} · {Portal} · {Match}% · {Status} · [View]({url})`. Every application sent must be visible in Slack.
- Only jobs posted within the last 2 weeks appear. Noida/Remote jobs rank first among equal matches.
- Never include screening answers (CTC, notice period) in Slack.
- Match emoji/label: 85–100 :large_green_circle: Strong · 70–84 :large_yellow_circle: Good · 50–69 :large_orange_circle: Partial.
