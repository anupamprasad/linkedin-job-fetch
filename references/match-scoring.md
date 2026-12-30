# Profile Match % Rubric

Score each job 0–100 by summing the components below, then round to a whole number.

| Component | Weight | How to score |
|---|---|---|
| Skills overlap | 45 | (required/preferred skills present in the user's profile ÷ skills listed in the job). Weight "required" skills 2× over "nice to have". A mandatory certification or degree the user lacks (e.g. PMP, automotive engineering) is a gap. |
| Title & seniority fit | 20 | 20 = same/near-identical title and level; 12 = adjacent role or one level off; 5 = different function; 0 = unrelated |
| **Location fit** | **20** | **20 = Noida / Greater Noida, or Remote (India or anywhere); 12 = elsewhere in Delhi NCR (Gurugram, Delhi, Ghaziabad, Faridabad) on-site or hybrid; 12 = Gulf city (UAE, Saudi Arabia, Qatar, Oman, Bahrain, Kuwait) — the user opted into these by adding Naukrigulf; 5 = other city but the role says remote-friendly or relocation help; 0 = other city, on-site, needs relocation** |
| Experience fit | 10 | 10 = user's years fall inside or above the requested range; 6 = within ±1–2 years below; 0 = far off (e.g. a 2–3 yr role for a 15 yr profile) |
| Industry/domain | 5 | 5 = same industry as recent roles (fintech, gaming, SaaS, automotive-tech, AI workflows); 2 = adjacent; 0 = unrelated |

Why location is 20: the user is based in Noida, so Noida and remote roles are the practical ones. A strong skills match in another city should still show, but it will rank below a similar Noida or remote role.

The same rubric applies to all four portals (LinkedIn, Naukri.com, Naukrigulf, iimjobs), so scores are comparable in one ranked list. On iimjobs the experience band is often in the title, e.g. "(12-18 yrs)"; use it for Experience fit.

## Apply threshold
LinkedIn, Naukri.com and iimjobs: only jobs with Match ≥ 70% (Good or Strong) are applied to.
**Naukrigulf: Match ≥ 60%.** Its jobs are almost all in the Gulf, which scores 12 of 20 for location, so a perfect Gulf match tops out around 92% and a typical good one lands at 55–68%. The user opted into Gulf roles and approved a 60% Naukrigulf job on 2026-12-07, so the bar is 60% there.
Jobs under their portal's threshold are shown in the alert with status `Not applied (below <threshold>%)`.

## Labels shown in Slack

| Match % | Emoji | Label |
|---|---|---|
| 85–100 | :large_green_circle: | Strong match |
| 70–84 | :large_yellow_circle: | Good match |
| 50–69 | :large_orange_circle: | Partial match |

## Freshness
Jobs posted more than 2 weeks ago are never scored or shown (see SKILL.md Step 3). "2 weeks ago" is still included; "3 weeks ago" and older are skipped.

## Notes
- Be honest: don't inflate scores to make the list look better.
- Always give a one-line reason (strongest overlap + biggest gap).
- The % is an estimate from the visible job text and profile, not a LinkedIn metric. Say so once in the footer.

## Feed posts (LinkedIn hiring posts)
Same rubric, using what the post says. Posts are short, so missing parts score neutral rather than zero:
- **Skills (45)**: keywords in the post text; if the post lists no skills, give 25 (role match alone).
- **Title (20)**, **Location (20)**, **Industry (5)**: as for jobs.
- **Experience (10)**: as for jobs; not stated → 5.
Cap feed-post matches at 84% (Good) unless the post includes a full JD: a post is rarely enough to call a Strong match.
