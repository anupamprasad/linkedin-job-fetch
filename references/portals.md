# Portal Guide — LinkedIn · Naukrigulf · iimjobs · LinkedIn feed · Naukri.com

Per-portal URLs, login check, listing extraction and apply flow. Portal markup changes often, so these steps find things **by visible text**, not by brittle class names. If a step doesn't match what's on screen, read the page text, adapt, and note it in the chat summary.

Helper used on all portals (Control Chrome `execute_javascript`; with Claude in Chrome, use `find` + click instead):

```js
// Click the first visible, enabled button/link whose text matches. Returns what it clicked.
var re=/^(easy apply|apply|apply now)$/i;   // change per step
var el=[...document.querySelectorAll('button,a,[role=button]')]
  .find(e=>e.offsetParent!==null && !e.disabled && re.test((e.innerText||e.getAttribute('aria-label')||'').trim()));
if(el){el.click();} JSON.stringify({clicked: el ? (el.innerText||el.getAttribute('aria-label')).trim() : null})
```

---

## 1. LinkedIn

| | |
|---|---|
| Login check | https://www.linkedin.com/feed/ shows the user's name |
| Listings | https://www.linkedin.com/jobs/ + search URLs in SKILL.md Step 2 (`&f_AL=true` = Easy Apply only) |
| Job link | `https://www.linkedin.com/jobs/view/<id>/` |
| Apply type | Detail page button says **Easy Apply** → `easy_apply`; says **Apply** with an external-link icon → `external` |

**Easy Apply flow**
1. Open the job page; confirm the title/company match the apply list entry and no "Application submitted" / "Applied … ago" text is shown (else `already_applied`).
2. Click **Easy Apply** (button `aria-label="Easy Apply to this job"`). The modal is a native `<dialog open>` (not `role=dialog`): select it with `document.querySelector('dialog[open]')`.
3. Loop, at most 8 steps:
   - Read the dialog text and its inputs. **Contact info** and **Resume** steps are pre-filled: make sure the selected resume is **Anupam Prasad - Delivery Manager Resume.pdf** (click its card if another is selected; if it is missing, upload it from `~/.linkedin-job-fetch/`). Untick nothing else.
   - **Additional questions**: LinkedIn often pre-fills answers the user saved on earlier applications; keep those (they're the user's own) and report them in the tracker note. Fill each *empty required* field (label ends with `*`, or a radio group with nothing checked) from `apply-answers.json` / profile (see "Answer mapping"). Optional fields (e.g. Middle name) may stay empty. If any required field can't be answered honestly → close with the dialog's **×** (top-right of the dialog), choose **Save** in "Save this application?" so the user can finish it, and mark `needs_input` with the question text.
   - Click **Next** / **Review** until the button says **Submit application**.
4. On the review step, check company + title once more, untick the **"Follow <Company>"** checkbox, then click **Submit application**.
5. Success = page text "Application submitted" / "Your application was sent". Mark `applied`.
6. Validation error you can't fix from the answers file → × → Save, `needs_input`.

Typical `needs_input` questions seen: years with a specific technology or AI/ML, legal declarations (criminal record, health/leave, passport, prior employment or interviews with the company), night shifts, domain-specific experience (ITSM implementations, Salesforce). Add answers to `apply-answers.json` (e.g. under `skill_years` or new keys) to let future runs complete them.

---

## 2. Naukrigulf

| | |
|---|---|
| Login check | https://www.naukrigulf.com/jobseeker/recojobs loads a job list (not a login form) and the header shows the user's name/profile menu |
| Listings | https://www.naukrigulf.com/jobseeker/recojobs (recommended). If thin, search e.g. `https://www.naukrigulf.com/technical-program-manager-jobs` / `https://www.naukrigulf.com/delivery-manager-jobs` and keep the user's experience band |
| Job link | The job card's link, usually `https://www.naukrigulf.com/<slug>-jid-<id>`; job ID = the number after `jid-` |
| Card fields | Title, company, experience ("12-18 Years"), location (city, country), posted date ("Posted on 03 Dec" or "x days ago"), sometimes salary |
| Apply type | **Apply** on the job page → `portal_apply`; **Apply on company site** / redirect → `external` |

Extract cards by reading the page text and the job links:

```js
var seen={},jobs=[];
document.querySelectorAll('a[href*="-jid-"]').forEach(a=>{
  var m=a.href.match(/-jid-(\d+)/); if(!m||seen[m[1]])return; seen[m[1]]=1;
  var card=a.closest('div,li,article')||a;
  for(var i=0;i<4&&card.parentElement&&(card.innerText||'').length<120;i++)card=card.parentElement;
  jobs.push({id:m[1],url:a.href.split('?')[0],text:(card.innerText||'').replace(/\s+\n/g,'\n').slice(0,300)});
});
JSON.stringify({total:jobs.length,jobs:jobs})
```

Scroll the window (`window.scrollTo(0,document.body.scrollHeight)`) 2–3 times before extracting if the list lazy-loads, or open page 2 of the list.

**Apply flow**
1. Open the job page; if it shows "Applied" → `already_applied`.
2. Click **Apply**. Naukrigulf applies with the CV on the user's profile. If it opens a questionnaire / "Recruiter questions", answer only from the answers file; otherwise close it without submitting and mark `needs_input`.
3. The profile CV is `Anupam Prasad - Delivery Manager Resume.pdf` (uploaded 2026-12-18). If a "Your profile is incomplete / update CV" prompt appears, **don't edit the profile**: close it, mark `needs_input` ("profile update requested").
4. Success = "Applied successfully" / "You have applied" / button turns to "Applied". Mark `applied`.
5. Mostly Gulf locations (UAE, KSA, Qatar…): score them with the Gulf rule in `match-scoring.md`.

---

## 3. iimjobs

| | |
|---|---|
| Login check | https://www.iimjobs.com shows the user's name / "My Profile" menu, not "Login / Register" |
| Listings | The logged-in "Recommended jobs" / "Jobs for you" feed; plus search `https://www.iimjobs.com/search/Technical%20Program%20Manager` and `.../Delivery%20Manager`, filtered to experience 12–20 yrs and Noida / Delhi NCR / Remote where the filters exist |
| Job link | Usually `https://www.iimjobs.com/j/<slug>-<id>.html`; job ID = the trailing number |
| Card fields | Title (often contains "(12-18 yrs)"), company/recruiter, location, posted date, views/applications |
| Apply type | **Apply** on the job page → `portal_apply`; redirect to an external site → `external` |

Extract cards:

```js
var seen={},jobs=[];
document.querySelectorAll('a[href*="/j/"]').forEach(a=>{
  var m=a.href.match(/-(\d+)\.html/); if(!m||seen[m[1]])return; seen[m[1]]=1;
  var card=a.closest('div,li,article')||a;
  for(var i=0;i<4&&card.parentElement&&(card.innerText||'').length<120;i++)card=card.parentElement;
  jobs.push({id:m[1],url:a.href.split('?')[0],text:(card.innerText||'').slice(0,300)});
});
JSON.stringify({total:jobs.length,jobs:jobs})
```

Experience is often in the title — "(12-18 yrs)" — use it for the experience field and scoring.

**Apply flow**
1. Open the job page; "Applied" shown → `already_applied`.
2. Click **Apply**. iimjobs applies with the profile's CV. Recruiters may attach **screening questions** (notice period, current/expected CTC, free-text "Why you?"). Answer factual ones from the answers file. Free-text answers: only if the answers file has a `short_pitch`; otherwise close without submitting, `needs_input`.
3. If asked to upload a CV, upload `~/.linkedin-job-fetch/Anupam Prasad - Delivery Manager Resume.pdf` (if the upload is refused: close, `needs_input` "CV upload requested"). If asked to pay for a premium/priority apply, don't or skip the paid option and use the normal apply if offered.
4. Success = "Applied successfully" / "Application submitted" / button turns to "Applied". Mark `applied`.

---

## 4. LinkedIn feed (hiring posts)

Recruiters and hiring managers often announce openings as **posts** ("We're hiring a Delivery Manager…") that never appear under Jobs. This step reads them. It is **read-only**: no likes, comments, reposts, follows, DMs or emails.

| | |
|---|---|
| Login check | Same as LinkedIn (§1) |
| Sources | 1. Home feed https://www.linkedin.com/feed/ <br>2. Post search, latest first, past week — one per role: `https://www.linkedin.com/search/results/content/?keywords=<q>&datePosted=%22past-week%22&sortBy=%22date_posted%22` with `<q>` = `hiring "technical program manager"`, `hiring "project manager"`, `hiring "technical project manager"`, `hiring "delivery manager"`, `hiring "program manager"` (URL-encode) |
| Extractor | `references/linkedin-feed-extract.js`: run it whole with Claude in Chrome `javascript_tool` on each page (it scrolls 4×, expands "…more" inside posts, and returns JSON) |
| Post link | `https://www.linkedin.com/feed/update/<urn>/` (the extractor reads the URN; verified to open the same post) |
| Budget | Home feed + up to 5 searches = 6 page loads |

**What the extractor keeps**: not promoted; the **post body** (not the author's headline) names one of the user's roles (Program/Project/Delivery/Engagement/Release/Implementation Manager or Lead/Head, TPM, Scrum Master, Head of Delivery/PMO) **and** has a hiring signal (hiring, looking for, opening, vacancy, share CV, apply…); posted ≤ 14 days ago. Each result has `urn, url, author, headline, age_days, roles[], job_ids[], apply_links[], has_email, text`.

**Then, per post (Claude reads `text`):**
1. Drop posts that aren't actually an opening (e.g. someone announcing their own new job, "open to work", course ads, generic job-board spam listing 10+ unrelated roles).
2. Pull out: **role**, **company** (from the text; else the author's company from the headline; else `Not specified`), **location**, **experience**, **salary** (only if written), **how to apply** — one of: `LinkedIn job` (post links `/jobs/view/<id>`), `link in post` (`apply_links`), `email / DM in post` (`has_email` or "DM me"), `comment "interested"`.
3. A post that links a LinkedIn job (`job_ids`) → add that job to the normal LinkedIn job list (Step 4 onward: score, apply via Easy Apply). Don't list it twice.
4. All other posts → score with `references/match-scoring.md` "Feed posts", de-duplicate (same author + same role, or same company + role as a job already in the alert), keep the top 10 with Match ≥ 50%.
5. Tracker key `linkedin-post:<urn>`, status `feed_post` (alerted, not applied), so the same post isn't alerted again on later runs.

**Never** apply through a feed post: don't send the email, DM the author, comment, or open external forms. The user follows up from the Slack link.

---

## 5. Naukri.com

India's main job portal; a separate site and account from Naukrigulf. Tracker key `naukri:<job_id>`, portal name `Naukri.com`.

| | |
|---|---|
| Login check | https://www.naukri.com/mnjuser/recommendedjobs shows "Recommended jobs for you" (not a login form) |
| Listings | 1. https://www.naukri.com/mnjuser/recommendedjobs <br>2. Searches, last 15 days, for the user's 16 years: `https://www.naukri.com/<role>-jobs-in-noida?experience=16&jobAge=15` and `https://www.naukri.com/<role>-jobs?experience=16&jobAge=15&wfhType=2` (remote), with `<role>` = `technical-program-manager`, `delivery-manager`, `program-manager`, `technical-project-manager` |
| Extractor | `references/naukri-extract.js`: wait ~5 s after the page loads, then run it whole. If it reports 0 cards, wait and retry once. Output is cut at ~1,000 characters (about 4 jobs): the first line gives the count, so read the rest from the same page with `jobs.slice(4,8).join("\n")`, `jobs.slice(8,12)…` until all are read |
| Job link | `https://www.naukri.com/job-listings-<slug>-<id>`; job ID = the trailing 12 digits |
| Apply type | Job page button `#apply-button` "Apply" → `portal_apply`; `#company-site-button` "Apply on company site" → `external`. Neither is on the card, so open the job. Walk-in jobs → `external` |

Search is loose (architects and developers show up for "technical program manager"), so the extractor filters by title. `jobAge=15` still needs the 2-week freshness check.

**Before applying**, open https://www.naukri.com/myapply/historypage once per run: it lists what the user already applied to on Naukri.com. A job with the same title + company there → `already_applied`.

**Apply flow**
1. Open the job page; check title and company match the apply list, and read the full description for the final score. "Applied" shown instead of the button → `already_applied`.
2. **Clicking Apply submits straight away when the recruiter has no questions; there is no review step.** So click it only for a job already on the apply list (interactive runs: only after the user's confirmation), once, and never click it to "see what happens".
3. If a question panel (chat style, one question at a time) opens, the application is not sent until it is finished. Answer from the answers file per "Answer mapping", pressing Save after each. If a question can't be answered honestly, close the panel with its × and mark `needs_input` with the question text.
4. Success = the page says "You have successfully applied" / "Applied to …" or the button turns to "Applied". Not visible → look for the job on the history page. Only then mark `applied`; otherwise `failed` ("no confirmation").
5. The profile CV is `Anupam Prasad - Delivery Manager Resume.pdf` (seen on the profile 2026-12-30). If a prompt asks to update the profile, CV or skills, skip it; if it can't be skipped, `needs_input`.
6. Never use: the multi-select checkboxes + bulk **Apply** on the recommended page, "Apply with an AI resume", Naukri Pro / Naukri 360 auto-apply or any paid service, **Save**, **Hide**, "Send me jobs like this", recruiter chat.

---

## Answer mapping (all portals)

| Question looks like | Answer from |
|---|---|
| Total years of experience | `years_experience` (profile / answers file) |
| Years with <skill> | `skill_years[<skill>]` in answers file; if absent and the skill is a core profile skill (Agile, Jira, program/delivery management, stakeholder mgmt), `years_experience`; otherwise **needs_input** |
| Notice period / earliest start | `notice_period_text` in free-text fields; `notice_period_days` (a number, e.g. 0 for immediate) when the field only accepts digits (LinkedIn shows "Invalid input" otherwise) |
| Current CTC / expected CTC | `current_ctc` / `expected_ctc` (as written, with currency) |
| Willing to relocate? / commute? | `willing_to_relocate` (+ `relocation_regions`) |
| Work authorisation / visa / sponsorship | `work_authorisation` |
| Current location | `current_location` |
| Highest education | `education` |
| Phone / email | Leave the portal's pre-filled value; never type new contact details |
| Anything else (yes/no on certifications, specific tools, legal declarations, diversity questions) | Answers file if present; else **needs_input** (diversity/optional ones: "Prefer not to say" only if offered and optional) |
