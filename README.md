# linkedin-job-fetch

A Claude skill plus a GitHub Actions pipeline that finds matching jobs and posts them to Slack `#job-alert`.

- **Skill** (`SKILL.md`, `references/`): run in Claude with a Chrome browser tool. Fetches from **LinkedIn, Naukri.com, Naukrigulf (recommended jobs) and iimjobs**, scores every job against your profile, **applies to every match ≥ 50%** on all four portals (LinkedIn Easy Apply, Naukri.com/Naukrigulf/iimjobs in-site Apply), records each job's status in `~/.linkedin-job-fetch/applications.json`, and posts one Slack alert with portal + application status per job. It also reads **hiring posts in your LinkedIn feed** (home feed + post search for Program/Project/Delivery Manager roles, past week) and lists the relevant ones in a separate Slack section with who posted, how to apply and the post link (read-only: it never comments, DMs or emails).
  - Before the first run: sign in to all four portals in Chrome, and copy `references/apply-answers.example.json` to `~/.linkedin-job-fetch/apply-answers.json` and fill it in (notice period, CTC, relocation…). Questions the file can't answer are never guessed: the job is marked *needs your input* instead.
- **Pipeline** (`.github/workflows/daily-job-fetch.yml`): runs every day at **10:00 AM IST** (primary slot `33 4 * * *` UTC, plus fallback slots at 10:37, 11:11 and 12:47 IST; a once-per-day guard keeps it to one alert), headless, read-only (it never applies). Fetches **LinkedIn** (public job pages) and **iimjobs** (public JSON API), scores each job with the same rubric (Noida/remote weighted 20 of 100, jobs older than 2 weeks skipped, de-duplicated across days) and posts one Slack alert showing the portal for each job.
  - **Naukrigulf is not in the pipeline.** It is behind Akamai bot protection, and the pipeline won't try to get around that. Naukrigulf is covered by the Chrome skill only.
  - **Naukri.com is not in the pipeline either.** It is read through your signed-in Chrome (recommended jobs + searches), so only the Chrome skill covers it.

## One-time setup (GitHub → Settings → Secrets and variables → Actions)

| Secret | What it is |
|---|---|
| `SLACK_WEBHOOK_URL` | Incoming Webhook for `#job-alert` (api.slack.com/apps → Incoming Webhooks → Add to `#job-alert`) |

No portal login or cookie is needed: both sources are public. (`LINKEDIN_LI_AT` is no longer used and can be deleted.)

## First run
Actions → **Job Fetch - LinkedIn + iimjobs** → **Run workflow** with *Dry run* ticked. Check the log to see the message it would post, then run once with Dry run off.

## What to know (read this)
- **Rate limits.** LinkedIn's public pages return HTTP 429 to GitHub's shared cloud IPs in most runs (6 of 8 in early Dec 2026), mainly on the job-detail endpoint; the same requests from a home connection return 200. The pipeline therefore treats LinkedIn as best effort: search gets 3 tries with 60/120 s backoff, detail pages only 2 tries with slower pacing (at most 6 opened), and LinkedIn gets an 8-minute budget. A block partway through still posts what was found (unscored jobs as links); if LinkedIn search is blocked entirely, iimjobs results are still posted. For reliable LinkedIn coverage (and Naukrigulf, and applying), run the Chrome skill on your Mac daily.
- **Portal terms** restrict automated access. The pipeline is light (about 15 requests per portal per day, with pauses) and read-only.
- **Scoring is heuristic.** `scripts/scoring.py` and `profile.json` apply the rubric in `references/match-scoring.md` with keyword rules. Edit `profile.json` (skills, searches, gap terms) to tune it. `python -m unittest discover -s tests` checks it.
- **GitHub scheduling.** Scheduled runs can start late (observed: 9–11 hours late in Dec 2026) or be dropped. The workflow therefore has four cron slots and a `posted-<IST date>` cache marker: the first slot that succeeds posts, later slots see the marker and exit in seconds. A manual non-dry run also sets the marker. A run that LinkedIn blocks completely (exit 2) sets no marker, so the next slot retries.
- **The LinkedIn feed is skill-only.** Feed posts need your login, so the headless pipeline can't read them.
- GitHub disables scheduled workflows after 60 days without repo activity.
- **Endpoints can change.** LinkedIn's `jobs-guest` markup and iimjobs' `gladiator.iimjobs.com/job/search` / `job/detail` API are what the scripts read. If a source reports 0 cards, look there first.

## Files
```
SKILL.md, references/        the Claude skill (portals.md = per-portal fetch/apply steps,
                             apply-answers.example.json = screening-answer template,
                             linkedin-feed-extract.js = reads hiring posts from the LinkedIn feed,
                             naukri-extract.js = reads Naukri.com job cards)
profile.json                 profile summary, searches, skill groups, gap rules (no secrets)
scripts/scoring.py           parsing, scoring, Slack formatting (unit-tested)
scripts/job_fetch_public.py  daily runner (LinkedIn public pages + iimjobs) used by the workflow
scripts/iimjobs.py           iimjobs fetcher (search + job detail)
scripts/job_fetch.py         older cookie-based Playwright runner (not used by the workflow)
tests/                       unit tests (scoring, parsing, end-to-end with stubbed network)
.github/workflows/           daily schedule + manual run
```
