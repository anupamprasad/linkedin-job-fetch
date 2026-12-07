# linkedin-job-fetch

A Claude skill plus a GitHub Actions pipeline that finds matching jobs and posts them to Slack `#job-alert`.

- **Skill** (`SKILL.md`, `references/`): run in Claude with a Chrome browser tool. Fetches from **LinkedIn, Naukrigulf (recommended jobs) and iimjobs**, scores every job against your profile, **applies to matches ≥ 70%** (LinkedIn Easy Apply, Naukrigulf/iimjobs in-site Apply), records each job's status in `~/.linkedin-job-fetch/applications.json`, and posts one Slack alert with portal + application status per job.
  - Before the first run: sign in to all three portals in Chrome, and copy `references/apply-answers.example.json` to `~/.linkedin-job-fetch/apply-answers.json` and fill it in (notice period, CTC, relocation…). Questions the file can't answer are never guessed: the job is marked *needs your input* instead.
- **Pipeline** (`.github/workflows/daily-job-fetch.yml`): runs every day at **10:00 AM IST** (`30 4 * * *` UTC), headless, read-only (it never applies). Fetches **LinkedIn** (public job pages) and **iimjobs** (public JSON API), scores each job with the same rubric (Noida/remote weighted 20 of 100, jobs older than 2 weeks skipped, de-duplicated across days) and posts one Slack alert showing the portal for each job.
  - **Naukrigulf is not in the pipeline.** It is behind Akamai bot protection, and the pipeline won't try to get around that. Naukrigulf is covered by the Chrome skill only.

## One-time setup (GitHub → Settings → Secrets and variables → Actions)

| Secret | What it is |
|---|---|
| `SLACK_WEBHOOK_URL` | Incoming Webhook for `#job-alert` (api.slack.com/apps → Incoming Webhooks → Add to `#job-alert`) |

No portal login or cookie is needed: both sources are public. (`LINKEDIN_LI_AT` is no longer used and can be deleted.)

## First run
Actions → **Job Fetch - LinkedIn + iimjobs** → **Run workflow** with *Dry run* ticked. Check the log to see the message it would post, then run once with Dry run off.

## What to know (read this)
- **Rate limits.** LinkedIn's public pages often return HTTP 429 to GitHub's cloud IPs. A block partway through still posts what was found (unscored jobs as links); if LinkedIn search is blocked entirely, iimjobs results are still posted.
- **Portal terms** restrict automated access. The pipeline is light (about 15 requests per portal per day, with pauses) and read-only.
- **Scoring is heuristic.** `scripts/scoring.py` and `profile.json` apply the rubric in `references/match-scoring.md` with keyword rules. Edit `profile.json` (skills, searches, gap terms) to tune it. `python -m unittest discover -s tests` checks it.
- **GitHub scheduling.** Scheduled runs can start late (sometimes hours at busy times), and GitHub disables scheduled workflows after 60 days without repo activity.
- **Endpoints can change.** LinkedIn's `jobs-guest` markup and iimjobs' `gladiator.iimjobs.com/job/search` / `job/detail` API are what the scripts read. If a source reports 0 cards, look there first.

## Files
```
SKILL.md, references/        the Claude skill (portals.md = per-portal fetch/apply steps,
                             apply-answers.example.json = screening-answer template)
profile.json                 profile summary, searches, skill groups, gap rules (no secrets)
scripts/scoring.py           parsing, scoring, Slack formatting (unit-tested)
scripts/job_fetch_public.py  daily runner (LinkedIn public pages + iimjobs) used by the workflow
scripts/iimjobs.py           iimjobs fetcher (search + job detail)
scripts/job_fetch.py         older cookie-based Playwright runner (not used by the workflow)
tests/                       unit tests (scoring, parsing, end-to-end with stubbed network)
.github/workflows/           daily schedule + manual run
```
