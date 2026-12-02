---
name: linkedin-job-fetch
description: Fetch relevant job matches from the user's LinkedIn Jobs tab (profile linkedin.com/in/prasad-a, account anupam200@gmail.com) using a Chrome browser tool, score each against the user's profile (Noida and remote roles weighted higher), skip jobs older than 2 weeks, and post a clean, scannable alert to the Slack channel #job-alert with company, role, link, experience required, match %, location and salary. Use whenever the user asks to check LinkedIn jobs, fetch/find/scan matching or recommended jobs, run the job alert, send job matches to Slack, or says "linkedin-job-fetch" — even if they don't mention Slack or LinkedIn explicitly (e.g. "any new jobs for me today?").
compatibility: Needs a Chrome browser tool (Claude in Chrome, or the Control Chrome connector with execute_javascript) and the Slack connector. Optional filesystem access (Cowork / Claude Code) for the profile cache.
---

# LinkedIn Job Fetch → Slack Alert

Reads the user's personalised job listings on LinkedIn through Chrome, scores them against the user's profile, and posts a formatted digest to Slack.

## Fixed configuration

| Setting | Value |
|---|---|
| Profile | https://www.linkedin.com/in/prasad-a/ |
| LinkedIn account | anupam200@gmail.com |
| Browser | Chrome (user's own profile, so the existing LinkedIn session is reused) |
| Slack channel | `#job-alert` (private; channel ID `C0CN4CLGT5H`; if that ID fails, re-find it with `slack_search_channels`) |
| Max jobs per alert | 10 (top by match %), unless the user asks for more |
| **Freshness rule** | **Skip jobs posted more than 2 weeks ago** |
| **Location priority** | **Noida and Remote rank highest** (see `references/match-scoring.md`) |
| Profile cache | `~/.linkedin-job-fetch/profile-cache.json`, valid for 7 days |

## Credentials & staying logged in

**Never ask for, type from memory, store, or write into any file a password, cookie, session token or 2FA code.** The skill only knows which *account* to expect.

Staying logged in is handled by **Chrome itself**: once the user has signed in to LinkedIn in their Chrome, the session persists. The profile cache is a separate speed-up and does not replace the login.

Login check (every run): in the dedicated tab (see Browser rules), open https://www.linkedin.com/feed/. If the feed loads and shows the user's name, continue. If a login wall, password, 2FA, CAPTCHA or "verify it's you" step appears, **stop and hand control to the user** ("LinkedIn needs you to finish signing in for anupam200@gmail.com. Tell me once you're in."). If a different account is signed in, stop and say so.

## Browser rules (important)

These come from real runs with the Control Chrome connector, which can open URLs, read text and run JavaScript, but cannot click or scroll by itself.

1. **Use one dedicated tab.** Open it with `open_url` (`new_tab: true`), call `list_tabs` once to get its ID, and pass that `tab_id` on **every** later call. Never use `new_tab: false` and never rely on "the current tab": the user's active tab can change between calls and you would read or navigate their other work. Close the dedicated tab at the end.
2. **Touch only LinkedIn.** Never read, script or navigate the user's other tabs (WhatsApp, Docs, ChatGPT, GitHub, etc.), even though `list_tabs` shows them.
3. **Wait for the SPA to render.** LinkedIn pages are blank for a few seconds. If `get_page_content` returns nothing or very little (body text under ~1,000 chars), call again. Retry up to 3 times, then report it.
4. **Intermittent error.** "Chrome is not running" after tabs were listed fine usually means a transient failure or that Chrome's *View → Developer → Allow JavaScript from Apple Events* (macOS) is off. Retry once. If it persists, tell the user to tick that setting.
5. **`execute_javascript` quirks.** Always return a string: wrap results in `JSON.stringify(...)`. A returned object, or a Promise, only gives "JavaScript executed". There is no `await`/`setTimeout` trick, so do waiting by making another call.

### Scrolling to load more jobs (the fix for "only 7 listings")
The results list lazy-loads and lives in an inner scrollable container, not the window. Scroll it with JavaScript, then read.

```js
// call 1..3 times, each in its own execute_javascript call, then extract
var els=[...document.querySelectorAll('div,ul,section')]
  .filter(e=>e.scrollHeight>e.clientHeight+200 && getComputedStyle(e).overflowY!='visible');
els.forEach(e=>e.scrollTo(0,e.scrollHeight));
JSON.stringify({scrolled:els.length})
```

### Extracting job cards with IDs
Job IDs are in a `componentkey` attribute on each card, not in `<a href>` on the search-results page:

```js
var seen={},jobs=[];
document.querySelectorAll('[componentkey^="job-card-component-ref-"]').forEach(c=>{
  var id=c.getAttribute('componentkey').replace('job-card-component-ref-','');
  if(seen[id])return; seen[id]=1;
  var p=(c.innerText||'').split('\n').map(s=>s.trim()).filter(Boolean);
  jobs.push({id:id,title:p[0],lines:p.slice(1,8).join(' | ').slice(0,160)});
});
JSON.stringify({total:jobs.length,jobs:jobs})
```

Card text gives title, location (with Remote/Hybrid/On-site), posting age and sometimes salary. Company may be missing on some cards, so read it from the detail page. Canonical link is `https://www.linkedin.com/jobs/view/<id>/`.

## Profile cache (temporary, local)

- **Check first.** If file tools reach the user's machine, read `~/.linkedin-job-fetch/profile-cache.json`. If `fetched_at` is under 7 days old, use it and skip Step 1.
- **Write after Step 1** a non-secret summary: `profile_url, fetched_at, headline, current_title, years_experience, skills[], industries[], location, preferred_titles[], preferred_locations[]`.
- **Never cache** passwords, cookies, tokens, phone, email, or full profile text. Refresh after 7 days or on "refresh profile"; delete on request.
- **No access to the user's files** (e.g. a sandbox container, or Claude in Chrome alone): skip caching silently.

## Workflow

### Step 1 — Read the profile (matching baseline)
Unless a fresh cache exists, open the profile URL in the dedicated tab and read: headline, current title, years of experience, skills, industries, location, "open to" titles/locations. Write the cache if possible.

### Step 2 — Collect listings (aim for 25+ cards)
Sources, in order:
1. https://www.linkedin.com/jobs/ — "Jobs that match your profile" and "More jobs for you".
2. A search page for the user's target roles, e.g. `https://www.linkedin.com/jobs/search-results/?keywords=Technical+Program+Manager&origin=JobSearchOrigin_INFINITE_JOBS_LANDING` (also try `Delivery+Manager`). Add `&f_TPR=r1209600` to ask LinkedIn for the last 2 weeks, and optionally `&location=Noida` or `&f_WT=2` (remote).
3. `/jobs/collections/recommended/` often renders empty. Do not rely on it.

Scroll the results container (see above) 2–3 times, then extract cards. Merge and de-duplicate by job ID.

### Step 3 — Apply the freshness filter (before opening anything)
Read the posting age on each card.
- **Keep:** minutes, hours, days, and "1 week" or "2 weeks" ago.
- **Skip:** "3 weeks", "1 month" or older.
- "Reposted N ago" counts by the repost date. Say "Reposted" in the alert.
- If the age is missing, open the job; if still unknown, keep it and mark `Posted: Not specified`.

### Step 4 — Extract details for the best candidates
Pre-rank by title fit and location (Noida/Remote first), then open about 10–15 candidates in the dedicated tab (`https://www.linkedin.com/jobs/view/<id>/`) and read the page text after "About the job". Capture:
- **Company**, **title**, **URL** (canonical)
- **Location** and Remote/Hybrid/On-site
- **Experience required** (from the description, else seniority level, else `Not specified`)
- **Salary range** only if shown (card or description), else `Not disclosed`. Never estimate.
- **Posted** age, **key skills / mandatory certifications** (for scoring)

### Step 5 — Compute Profile Match %
Use `references/match-scoring.md` (skills 45, title 20, experience 10, **location 20**, industry 5). Round to a whole number, add a one-line reason. Drop anything under 50%, unless fewer than 3 jobs remain.

### Step 6 — Rank & de-duplicate
Sort by Match % desc; ties go to Noida/Remote, then recency. Remove duplicates (same company + title). Keep the top 10.

### Step 7 — Send the Slack alert to #job-alert
Load Slack tools via `tool_search` ("slack send message"), then `slack_send_message` with `channel_id` = `C0CN4CLGT5H`. Follow `references/slack-format.md`. This Slack tool takes standard Markdown (`**bold**`, `[text](url)`), not Slack's native `*bold*` / `<url|text>`.

### Step 8 — Clean up and confirm in chat
Close the dedicated tab. Reply in 2–4 lines: jobs scanned, how many were skipped as older than 2 weeks, how many posted, the top match, and the Slack message link. Mention anything left out and why.

## If nothing is found
Scheduled run: post one short line to #job-alert ("No new matching jobs in the last 2 weeks"). Interactive run: tell the user in chat.

## Guardrails
- **Read-only.** Never click Easy Apply, Apply, Save, Follow, Message or Connect, and never change profile or job preferences. JavaScript is used only to scroll lists and read text.
- **Light touch.** One pass, at most ~20 page loads, normal pacing, no looped reruns. LinkedIn's terms restrict automated collection, so stay on the user's own feed.
- **Stop on friction.** CAPTCHA, rate-limit warnings or "unusual activity" notices → stop, report, let the user decide.
- **Privacy.** Post only job info to Slack: no contact details, credentials or screenshots of account pages.
- **Accuracy over completeness.** Prefer `Not specified` to a guess.
