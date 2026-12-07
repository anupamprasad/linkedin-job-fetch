# linkedin-job-fetch

A Claude skill plus a GitHub Actions pipeline that finds matching jobs and posts them to Slack `#job-alert`.

- **Skill** (`SKILL.md`, `references/`): run in Claude with a Chrome browser tool. Fetches from **LinkedIn, Naukrigulf (recommended jobs) and iimjobs**, scores every job against your profile, **applies to matches ≥ 70%** (LinkedIn Easy Apply, Naukrigulf/iimjobs in-site Apply), records each job's status in `~/.linkedin-job-fetch/applications.json`, and posts one Slack alert with portal + application status per job.
  - Before the first run: sign in to all three portals in Chrome, and copy `references/apply-answers.example.json` to `~/.linkedin-job-fetch/apply-answers.json` and fill it in (notice period, CTC, relocation…). Questions the file can't answer are never guessed: the job is marked *needs your input* instead.
- **Pipeline** below is unchanged: LinkedIn only and read-only (it never applies).
- **Pipeline** (`.github/workflows/daily-job-fetch.yml`): runs every day at **10:00 AM IST** (`30 4 * * *` UTC), headless, with the same rules:
  Noida and remote roles weighted higher (20 of 100 points), jobs older than 2 weeks skipped, match % per job, de-duplicated across days.

## One-time setup (GitHub → Settings → Secrets and variables → Actions)

| Secret | What it is |
|---|---|
| `SLACK_WEBHOOK_URL` | Incoming Webhook for `#job-alert` (api.slack.com/apps → Incoming Webhooks → Add to `#job-alert`) |
| `LINKEDIN_LI_AT` | Your LinkedIn `li_at` session cookie (Chrome → linkedin.com → DevTools → Application → Cookies → `li_at`) |

Never commit these values or paste them into chat. Treat `li_at` like a password.

## First run
Actions → **LinkedIn Job Fetch** → **Run workflow** with *Dry run* ticked. Check the log to see the message it would post, then run once with Dry run off.

## What to know (read this)
- **Session cookie, not login.** The runner can't use your Chrome, and Google sign-in can't be automated safely, so the pipeline reuses your `li_at` cookie. It expires or gets invalidated every so often. When LinkedIn asks for login or verification, the run stops and posts a warning to `#job-alert`. Replace the secret and re-run.
- **Datacenter IP risk.** LinkedIn may show a verification step for logins from GitHub's cloud IPs. Light usage (about 16 page loads per day) reduces this but does not remove it.
- **LinkedIn's terms** restrict automated access, and the account holder carries that risk. The job is read-only (no applying, saving or messaging).
- **Scoring is heuristic.** `scripts/scoring.py` and `profile.json` apply the rubric in `references/match-scoring.md` with keyword rules. Edit `profile.json` (skills, searches, gap terms) to tune it. `python -m unittest discover -s tests` checks it.
- **GitHub scheduling.** Cron can start a few minutes late, and GitHub disables scheduled workflows after 60 days without repo activity.
- **Search selectors** (`componentkey="job-card-component-ref-…"`) come from LinkedIn's current page markup and can change. If a run reports "no cards", that is the first place to look.

## Files
```
SKILL.md, references/        the Claude skill (portals.md = per-portal fetch/apply steps,
                             apply-answers.example.json = screening-answer template)
profile.json                 profile summary, searches, skill groups, gap rules (no secrets)
scripts/scoring.py           parsing, scoring, Slack formatting (unit-tested)
scripts/job_fetch.py         Playwright runner
tests/test_scoring.py        10 unit tests
.github/workflows/           daily schedule + manual run
```
