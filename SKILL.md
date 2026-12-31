---
name: linkedin-job-fetch
description: Fetch relevant job matches for the user from four portals — LinkedIn Jobs (profile linkedin.com/in/prasad-a, account anupam200@gmail.com), Naukri.com, Naukrigulf recommended jobs and iimjobs — plus hiring posts in the user's LinkedIn feed ("We're hiring a Delivery Manager…") — using a Chrome browser tool, score each against the user's profile and experience (Noida and remote roles weighted higher), skip jobs older than 2 weeks, apply to every match of 50%+ (LinkedIn Easy Apply, Naukri.com Apply, Naukrigulf Apply, iimjobs Apply), record each application's status, and post one scannable alert to the Slack channel #job-alert with portal, company, role, link, experience, match %, location, salary and application status. Use whenever the user asks to check, fetch, find, scan or apply to jobs, run the job alert, send job matches to Slack, check the LinkedIn feed for hiring posts, or says "linkedin-job-fetch" — even if they don't name a portal or Slack (e.g. "any new jobs for me today?", "apply to matching jobs").
compatibility: Needs a Chrome browser tool (Claude in Chrome preferred for applying, or the Control Chrome connector with execute_javascript) and the Slack connector. Filesystem access (Cowork / Claude Code) for the profile cache, the application tracker and the apply-answers file.
---

# Job Fetch & Apply (LinkedIn · Naukri.com · Naukrigulf · iimjobs + LinkedIn feed) → Slack Alert

Reads the user's personalised job listings on four portals and the hiring posts in their LinkedIn feed through Chrome, scores them against the user's profile, applies to every match of 50% or more, records the outcome, and posts one digest to Slack.

## Fixed configuration

| Setting | Value |
|---|---|
| Profile (matching baseline) | https://www.linkedin.com/in/prasad-a/ (+ `profile.json` in this repo) |
| Portals | **LinkedIn** https://www.linkedin.com/jobs/ · **Naukri.com** https://www.naukri.com/mnjuser/recommendedjobs · **Naukrigulf** https://www.naukrigulf.com/jobseeker/recojobs · **iimjobs** https://www.iimjobs.com |
| LinkedIn feed | Home feed + post search (past week, latest) for the user's roles: hiring **posts**, alerted only, never applied through (see `references/portals.md` §4) |
| Browser | Chrome (user's own profile, so existing sessions on all four portals are reused) |
| Slack channel | `#job-alert` (private; channel ID `C0CN4CLGT5H`; if that ID fails, re-find it with `slack_search_channels`) |
| Max jobs per alert | 15 across all portals (top by match %), unless the user asks for more |
| **Freshness rule** | **Skip jobs posted more than 2 weeks ago** (all portals) |
| **Location priority** | **Noida and Remote rank highest**; Gulf locations are acceptable for Naukrigulf (see `references/match-scoring.md`) |
| **Apply threshold** | **Match ≥ 50% on every portal** (set by the user on 2026-12-31; was 70%, Naukrigulf 60%). Below that: not applied |
| **Apply cap** | None: apply to every job at or above the threshold, best match first. A portal's own limit, CAPTCHA or "unusual activity" message still stops that portal |
| Profile cache | `~/.linkedin-job-fetch/profile-cache.json`, valid for 7 days |
| Application tracker | `~/.linkedin-job-fetch/applications.json` (status of every job ever applied/attempted) |
| **Resume** | `Anupam Prasad - Delivery Manager Resume.pdf` (updated 2026-12-18). Already uploaded to LinkedIn saved resumes and as the profile CV on Naukri.com, Naukrigulf and iimjobs; local copy `~/.linkedin-job-fetch/Anupam Prasad - Delivery Manager Resume.pdf`. Always apply with this one |
| Apply answers | `~/.linkedin-job-fetch/apply-answers.json` (template: `references/apply-answers.example.json`) |

Per-portal URLs, login checks, extraction and apply steps are in **`references/portals.md`**. Read it before Step 2.

## Credentials & staying logged in

**Never ask for, type from memory, store, or write into any file a password, cookie, session token, OTP or 2FA code.** The skill only knows which accounts to expect.

Staying logged in is handled by **Chrome itself**: the user signs in once to each portal in their Chrome, and the session persists.

Login check (every run, per portal — URLs in `references/portals.md`): if the page shows the user's name / profile menu, continue. If a login wall, password, OTP, CAPTCHA or "verify it's you" step appears, **stop that portal and hand control to the user** ("Naukrigulf needs you to finish signing in. Tell me once you're in, or say 'skip' to continue without it."). A portal that can't be signed in is skipped; the others continue, and the alert says which portal was skipped and why.

## Browser rules (important)

1. **Use one dedicated tab.** Open it with `open_url` (`new_tab: true`) / `tabs_create_mcp`, get its ID once, and pass that tab ID on **every** later call. Never rely on "the current tab". Close the dedicated tab at the end.
2. **Touch only the four portals** (LinkedIn includes its feed and post search). Never read, script or navigate the user's other tabs.
3. **Wait for SPAs to render.** If page text is empty or very short (< ~1,000 chars), read again. Retry up to 3 times, then report it.
4. **Intermittent error.** "Chrome is not running" after tabs were listed fine usually means a transient failure or that Chrome's *View → Developer → Allow JavaScript from Apple Events* (macOS) is off. Retry once; if it persists, tell the user.
5. **`execute_javascript` quirks.** Always return a string (`JSON.stringify(...)`). No `await`/`setTimeout`: wait by making another call. Clicking with the Control Chrome connector is done with `element.click()` in JavaScript; with Claude in Chrome use its click action.

### LinkedIn: scrolling and extracting cards
LinkedIn now redirects `/jobs/search/` to `/jobs/search-results/` (AI search). That page **drops the `location` and `f_WT` (remote) filters**, so put the place in the keywords instead (`Technical Program Manager Noida`, `Delivery Manager remote`) and keep `f_TPR=r1209600` (2 weeks) and `f_AL=true` (Easy Apply). Cards no longer carry a job-ID attribute; the ID sits in React props (`bindableModifiers`). One call scrolls and extracts:

```js
for(let i=0;i<3;i++){[...document.querySelectorAll('div,ul,section,main')].filter(e=>e.scrollHeight>e.clientHeight+200&&/auto|scroll/.test(getComputedStyle(e).overflowY)).forEach(e=>e.scrollTo(0,e.scrollHeight));await new Promise(r=>setTimeout(r,1800));}
var posted=[...document.querySelectorAll('p,span,div')].filter(e=>e.children.length==0&&/^Posted /.test((e.textContent||'').trim()));
function card(p){var c=p;for(var i=0;i<12&&c.parentElement;i++){if((c.parentElement.innerText.match(/\bPosted /g)||[]).length>=2)break;c=c.parentElement;}return c}
function idOf(c){var f=c[Object.keys(c).find(k=>k.startsWith('__reactFiber'))];for(var n=0;n<8&&f;n++,f=f.return){var p=f.memoizedProps;if(p&&p.bindableModifiers){var m=JSON.stringify(p.bindableModifiers).match(/"stringValue":"(\d{9,11})"/);if(m)return m[1];}}return null}
JSON.stringify(posted.map(card).map(c=>idOf(c)+' | '+[...new Set(c.innerText.split('\n').map(s=>s.trim()).filter(s=>s&&s!=='·'))].slice(0,7).join(' | ').slice(0,140)))
```

Canonical link is `https://www.linkedin.com/jobs/view/<id>/`. Cards that say **"Easy Apply"** are the ones the skill can apply to.

**Tool output is capped (~1,000 chars).** Keep each extraction's return value short (filter to role-relevant titles in the page, return compact lines), or stash results in `localStorage` under `jf_*` keys across page loads and read them back in chunks; remove the `jf_*` keys at the end of the run. Don't name a variable `top` (it clashes with `window.top`).

**Stability.** Long `browser_batch` runs on LinkedIn drop the extension connection, and some job pages freeze the renderer (seen on 2026-12-08). Open one job per call; if a page times out twice, skip that job, note it in the alert footer, and open a fresh tab if the tab stays frozen.

## Local files (temporary, non-secret)

- **Profile cache** — if `~/.linkedin-job-fetch/profile-cache.json` has `fetched_at` under 7 days old, use it and skip Step 1. Otherwise write after Step 1: `profile_url, fetched_at, headline, current_title, years_experience, skills[], industries[], location, preferred_titles[], preferred_locations[]`.
- **Application tracker** — `~/.linkedin-job-fetch/applications.json`, an object keyed by `"<portal>:<job_id>"`:
  ```json
  {"linkedin:4123456789": {"portal":"LinkedIn","company":"EY","title":"Technical Program Manager",
    "url":"https://www.linkedin.com/jobs/view/4123456789/","score":88,
    "status":"applied","status_at":"2026-12-07T10:12:00+05:30","note":""}}
  ```
  Statuses: `applied` · `already_applied` · `feed_post` (LinkedIn feed post, key `linkedin-post:<urn>`, alerted only) · `needs_input` · `external_apply` · `below_threshold` · `failed` · `skipped_cap` (old runs only; there is no cap now) · `skipped_by_user`. Read it at the start of every run; write it after every application attempt (not only at the end), so a crash doesn't lose status.
- **Apply answers** — `~/.linkedin-job-fetch/apply-answers.json`, filled in by the user from `references/apply-answers.example.json` (notice period, current/expected CTC, relocation, work authorisation, etc.). The skill only ever reads it. If it's missing, tell the user once and still apply where no extra questions are asked.
- **Never store** passwords, cookies, tokens, OTPs, phone, email, or full profile text in any of these files.
- **No access to the user's files** (e.g. Claude in Chrome alone): skip caching; keep the tracker in memory for this run, and in the Slack alert rely on the portal's own "Applied" badge to avoid re-applying.

## Workflow

### Step 1 — Read the profile (matching baseline)
Unless a fresh cache exists, open the LinkedIn profile in the dedicated tab and read headline, current title, years of experience, skills, industries, location, and "open to" titles/locations. Combine with `profile.json`. Write the cache if possible. Read the tracker and apply-answers files.

### Step 2 — Collect listings from all four portals (aim for 25+ LinkedIn, 15+ each elsewhere)
For each portal, in this order — **LinkedIn → Naukri.com → Naukrigulf → iimjobs** — do the login check, then collect cards as described in `references/portals.md`:
1. **LinkedIn** — https://www.linkedin.com/jobs/ ("Jobs that match your profile" / "More jobs for you"), plus searches `https://www.linkedin.com/jobs/search-results/?keywords=<role> <place>&f_TPR=r1209600&f_AL=true` for `Technical Program Manager`, `Delivery Manager`, `Program Manager` with `Noida` and `remote` (see "LinkedIn: scrolling and extracting cards").
2. **Naukri.com** — https://www.naukri.com/mnjuser/recommendedjobs plus the searches in `references/portals.md` §5, read with `references/naukri-extract.js`.
3. **Naukrigulf** — https://www.naukrigulf.com/jobseeker/recojobs (recommended jobs), plus a keyword search for the same roles if the reco list is thin.
4. **iimjobs** — the logged-in recommended / "Jobs for you" feed, plus a search for the same roles filtered to the user's experience band (12–20 yrs) and Noida / Delhi NCR / Remote.

Tag each card with its `portal` and portal job ID. De-duplicate within a portal by job ID, and across portals by normalised company + title (keep the version whose portal the skill can apply on, preferring LinkedIn Easy Apply).

5. **LinkedIn feed (hiring posts)** — after LinkedIn Jobs, in the same tab: run `references/linkedin-feed-extract.js` on the home feed and on each post-search URL in `references/portals.md` §4, then follow that section's per-post steps (filter real openings, extract role/company/location/experience/how to apply, move posts linking a LinkedIn job into the job list, score the rest). Skip posts already in the tracker as `feed_post`.

**Drop** any job whose tracker status is `applied` or `already_applied`, and any card the portal itself marks "Applied". The same opening is often on several portals: also drop a job whose normalised company + title already has `applied`/`already_applied` in the tracker under **another** portal, so the same employer never gets two applications.

**Re-check** jobs tracked as `below_threshold` or `skipped_cap`: if one is listed again, is still within 2 weeks and scores ≥ 50%, it goes on the apply list (many were skipped under the old 70%/60% bar).

### Step 3 — Apply the freshness filter (before opening anything)
- **Keep:** minutes, hours, days, "1 week"/"2 weeks" ago, or a posted date within the last 14 days.
- **Skip:** 3 weeks / 1 month or older (or a date older than 14 days).
- "Reposted N ago" counts by the repost date. Say "Reposted" in the alert.
- Age missing → open the job; if still unknown, keep it and mark `Posted: Not specified`.

### Step 4 — Extract details for the best candidates
Pre-rank by title fit and location (Noida/Remote first), then open every role-matching candidate that could reach 50%, up to about 20 per portal (new jobs first, then re-checks). If more are left over, say how many in the final summary; they are picked up on the next run. Capture:
- **Portal**, **company**, **title**, **URL** (canonical, tracking params stripped)
- **Location** and Remote/Hybrid/On-site
- **Experience required** (description, else the portal's experience field, else `Not specified`)
- **Salary** only if shown, else `Not disclosed`. Never estimate.
- **Posted** age, **key skills / mandatory certifications**
- **Apply type**: `easy_apply` (LinkedIn Easy Apply), `portal_apply` (Naukri.com / Naukrigulf / iimjobs in-site Apply), or `external` (redirects to a company site)

### Step 5 — Compute Profile Match %
Use `references/match-scoring.md` (skills 45, title 20, experience 10, **location 20**, industry 5). Experience fit matters: a role whose required range is far below or above the user's ~16 years scores low. Round, add a one-line reason. Drop anything under 50%, unless fewer than 3 jobs remain.

### Step 6 — Rank & pick the apply list
Sort by Match % desc; ties go to Noida/Remote, then recency. The top 15 go in the main alert.
The **apply list** is every scored job with Match ≥ 50%, on any portal, with apply type `easy_apply` or `portal_apply` and not already applied. It is **not** limited to the 15 jobs in the alert. Work through it best match first. Everything else gets a status now:
- Match under 50% → `below_threshold`
- `external` apply → `external_apply` (link only; never fill company career sites)

**Confirm once (interactive runs only):** before the first submission, list the apply list in chat in one compact block (portal · company · title · match %) and ask "Apply to these N jobs?". If the user's message that started the run already said to apply (e.g. "fetch and apply"), or the run is the user's scheduled task configured to apply, skip the question. If the user removes jobs, mark them `skipped_by_user` and don't apply.

### Step 7 — Apply
For each job in the apply list, follow the portal's apply steps in `references/portals.md`. General rules:
- **Resume**: always apply with the configured resume (`Anupam Prasad - Delivery Manager Resume.pdf`). On LinkedIn select it in the Resume step (it is in the saved resumes; it is the newest, but check the name). Naukri.com, Naukrigulf and iimjobs use the profile CV. If a portal asks for a CV upload during apply, upload only that file from `~/.linkedin-job-fetch/`; if the upload is refused, mark `needs_input` ("resume upload needed"). Use the contact details saved on the portal and never edit the rest of the profile.
- **Screening questions**: answer only from `apply-answers.json` and the profile (e.g. total years of experience = 16). For a skill-specific "years with X" question, use the profile's years only when the skill is clearly in the profile; otherwise leave the job. **Never guess, never invent, never tick a box the answers file doesn't support.** If any required question can't be answered → close the dialog without submitting, mark `needs_input` with the question text in `note`.
- Before the final **Submit**, read the review step to confirm it is the right job and that the resume shown is `Anupam Prasad - Delivery Manager Resume.pdf`. After submitting, confirm success from the page ("Application sent", "Applied", "Successfully applied"). Only then mark `applied`.
- Portal already shows "Applied" → `already_applied`.
- Anything goes wrong (dialog won't open, error, unexpected page) → `failed` with a short note; move on.
- Write the tracker after **each** job. Pace normally (a few seconds between applications).
- **Stop applying on that portal** at any CAPTCHA, OTP, "unusual activity", rate-limit or daily-limit message. Mark the remaining jobs `failed` (note: "stopped: <reason>"), report it, and continue with the next portal.

### Step 8 — Send the Slack alert to #job-alert
Load Slack tools via `tool_search` ("slack send message"), then `slack_send_message` with `channel_id` = `C0CN4CLGT5H`. Follow `references/slack-format.md`: one message covering all four portals, each job showing its **portal** and **application status** (`:white_check_mark: Applied`, etc.), plus a summary line of applications sent, then the **"From your LinkedIn feed"** section (top 10 hiring posts with role, company, location, experience, who posted, how to apply and the post link). Write each feed post to the tracker as `feed_post` after the message is sent. This Slack tool takes standard Markdown (`**bold**`, `[text](url)`), not Slack's native `*bold*` / `<url|text>`.

### Step 9 — Clean up and confirm in chat
Close the dedicated tab. Reply in 3–5 lines: jobs scanned per portal, hiring posts found in the feed, how many skipped as older than 2 weeks, **how many applied (per portal)**, how many need the user's input (and which questions), the top match, and the Slack message link. Mention any portal that was skipped and why.

## If nothing is found
Scheduled run: post one short line to #job-alert ("No new matching jobs in the last 2 weeks on LinkedIn, Naukri.com, Naukrigulf or iimjobs"). Interactive run: tell the user in chat.

## Guardrails
- **Feed is read-only.** Never like, comment on, repost or follow a post, DM its author, or email the address in it. Expanding "…more" inside a post is the only click.
- **Apply is the only write action.** The skill may click Easy Apply / Apply / Next / Review / Submit for jobs on the apply list. Never click Save, Follow, Message, Connect, "Promote", paid/premium upsells, and never change the user's profile, job preferences or alert settings (the only exception is selecting/uploading the configured resume, above).
- **No new accounts, no external career sites, no payments; the only file ever uploaded is the configured resume.** Jobs that redirect off-portal are alerted with a link only.
- **Honest answers only.** Every screening answer must come from `apply-answers.json` or the profile. When in doubt, `needs_input`.
- **Light touch.** One pass, at most ~20 page loads per portal plus the apply flows, normal pacing (a few seconds between applications), no looped reruns. Portal terms restrict automation; stay on the user's own feeds and accounts.
- **Stop on friction.** CAPTCHA, OTP, rate-limit or "unusual activity" → stop that portal, report, let the user decide.
- **Privacy.** Post only job info and application status to Slack: no contact details, CTC answers, credentials or screenshots.
- **Accuracy over completeness.** Prefer `Not specified` to a guess, and never mark `applied` without seeing the portal's confirmation.
