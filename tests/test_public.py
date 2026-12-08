import datetime as dt
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import job_fetch_public as P  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

TODAY = dt.date.today()


def card(jid, title, company, loc, days, salary=""):
    d = (TODAY - dt.timedelta(days=days)).isoformat()
    sal = f'<span class="job-search-card__salary-info">{salary}</span>' if salary else ""
    return (f'<li><div class="base-card base-search-card" data-entity-urn="urn:li:jobPosting:{jid}">'
            f'<a class="base-card__full-link" href="https://in.linkedin.com/jobs/view/x-{jid}"></a>'
            f'<h3 class="base-search-card__title">{title}</h3><h4 class="base-search-card__subtitle">{company}</h4>'
            f'<span class="job-search-card__location">{loc}</span>{sal}'
            f'<time class="job-search-card__listdate" datetime="{d}">{days} days ago</time></div></li>')


EY_DESC = ("Experience - 10-12 years. 12+ years in IT with 5+ years of program leadership. Own program management, "
           "roadmap, milestones and sprint planning in Agile/Scrum, Jira and Azure DevOps. Manage stakeholders, "
           "vendor coordination and financial tracking. Drive CI/CD, cloud, API delivery, QA and dashboards. "
           "Lead AI-enabled initiatives and risk management.")
DETAIL = '<div class="show-more-less-html__markup">{}</div>'
PAGES = {
    "4493893169": DETAIL.format(EY_DESC),
    "4486756993": DETAIL.format("Minimum of 12 years of experience. Strong .NET Core background. Agile sprint planning, "
                                "stakeholders, vendor risks, cloud and API-first delivery."),
    "4464532021": DETAIL.format("2–3 years of experience in embedded firmware hardware projects. Jira, project management."),
}
CARDS = "".join([
    card("4493893169", "Tech S and T-Technical Program Manager", "EY", "Noida, Uttar Pradesh, India", 4),
    card("4486756993", "Technical Project Manager", "Cognizant", "Noida, Uttar Pradesh, India", 3),
    card("4464532021", "Technical Project Manager", "Vecmocon", "Noida, Uttar Pradesh, India", 5),
    card("4400000001", "Program Manager", "OldCo", "Noida, Uttar Pradesh, India", 40),
    card("4400000002", "Delivery Manager", "PuneCo", "Pune, India", 2, "3.5M INR/yr - 5M INR/yr"),
])


def fake_get(url, **kw):
    if "seeMoreJobPostings" in url:
        return BeautifulSoup(f"<ul>{CARDS}</ul>" if "start=0" in url else "<ul></ul>", "html.parser")
    jid = url.rsplit("/", 1)[-1]
    return BeautifulSoup(PAGES.get(jid, DETAIL.format("Agile Jira stakeholders program management")), "html.parser")


def _ms(days_ago):
    return int(dt.datetime.combine(TODAY - dt.timedelta(days=days_ago), dt.time(12)).timestamp() * 1000)


IIM_ROWS = [
    {"id": 900001, "title": "Acme - Technical Program Manager", "jobdesignation": "Technical Program Manager",
     "min": 12, "max": 18, "createdTime": _ms(2), "location": [{"id": 1, "name": "Noida"}], "workFromHome": 0,
     "hideSal": 0, "minSal": 40, "maxSal": 55, "companyData": {"companyName": "Acme Fintech"},
     "jobDetailUrl": "https://www.iimjobs.com/j/acme-technical-program-manager-900001?ref=x",
     "tags": [{"id": 30, "name": "IT Program Management"}, {"id": 92}]},
    {"id": 900002, "title": "OldIIM - Delivery Manager", "jobdesignation": "Delivery Manager", "min": 12, "max": 16,
     "createdTime": _ms(30), "location": [{"name": "Delhi NCR"}], "hideSal": 1, "companyData": {"companyName": "OldIIM"}},
    {"id": 900003, "title": "JrCo - Associate Project Manager", "jobdesignation": "Associate Project Manager",
     "min": 1, "max": 3, "createdTime": _ms(1), "location": [{"name": "Chennai"}], "hideSal": 1,
     "companyData": {"companyName": "JrCo"}},
]
IIM_DESC = ("<p>Own program management, roadmap and sprint planning in Agile/Scrum with Jira. Manage stakeholders, "
            "vendors and risk. Drive CI/CD, cloud and API delivery, QA, dashboards and AI automation.</p>")


def fake_iim_get(url):
    if "/job/search" in url:
        return {"data": IIM_ROWS if "Technical" in url else []}
    jid = int(url.rsplit("=", 1)[-1])
    row = next(r for r in IIM_ROWS if r["id"] == jid)
    return {"data": {**row, "introText": IIM_DESC}}


class TestPublic(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(P.IIM, "_get", fake_iim_get)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_parse_cards(self):
        c = P.parse_cards(BeautifulSoup(f"<ul>{CARDS}</ul>", "html.parser"), False)
        self.assertEqual(len(c), 5)
        self.assertEqual(c["4493893169"]["company"], "EY")
        self.assertEqual(c["4493893169"]["age"], 4)
        self.assertEqual(c["4400000002"]["salary"], "3.5M INR/yr - 5M INR/yr")

    def test_end_to_end_dry_run(self):
        os.environ["DRY_RUN"] = "1"
        with mock.patch.object(P, "get", fake_get), mock.patch.object(P, "STATE", Path("/tmp/none/seen.json")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                P.main()
        out = buf.getvalue()
        self.assertIn("DRY RUN", out)
        self.assertIn("EY", out)
        self.assertIn("https://www.linkedin.com/jobs/view/4493893169/", out)
        self.assertNotIn("Vecmocon", out)   # junior/embedded role is dropped
        self.assertNotIn("OldCo", out)      # older than 2 weeks is skipped
        self.assertLess(out.index("EY"), out.index("Cognizant"))
        self.assertNotIn("PuneCo", out)     # on-site outside NCR scores under 50

    def test_rate_limited_details_still_posts_links(self):
        os.environ["DRY_RUN"] = "1"

        def blocked_details(url, **kw):
            if "jobPosting/" in url:
                raise P.Blocked("HTTP 429")
            return fake_get(url)
        with mock.patch.object(P, "get", blocked_details), mock.patch.object(P, "STATE", Path("/tmp/none/seen.json")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                P.main()   # must not sys.exit(2)
        out = buf.getvalue()
        self.assertIn("DRY RUN", out)
        self.assertIn("rate-limited job pages (HTTP 429)", out)
        self.assertIn("https://www.linkedin.com/jobs/view/4493893169/", out)
        self.assertNotIn("OldCo", out)

    def test_detail_pages_use_light_retry(self):
        os.environ["DRY_RUN"] = "1"
        calls = []

        def spy(url, **kw):
            calls.append((url, kw))
            return fake_get(url)
        with mock.patch.object(P, "get", spy), mock.patch.object(P, "STATE", Path("/tmp/none/seen.json")):
            with redirect_stdout(io.StringIO()):
                P.main()
        details = [kw for u, kw in calls if "jobPosting/" in u]
        searches = [kw for u, kw in calls if "seeMoreJobPostings" in u]
        self.assertTrue(details and searches)
        self.assertTrue(all(kw["attempts"] == 2 for kw in details))
        self.assertTrue(all(kw["attempts"] == 3 for kw in searches))
        self.assertLessEqual(len(details), P.MAX_DETAILS)

    def test_iimjobs_merged_into_alert(self):
        os.environ["DRY_RUN"] = "1"
        with mock.patch.object(P, "get", fake_get), mock.patch.object(P, "STATE", Path("/tmp/none/seen.json")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                P.main()
        out = buf.getvalue()
        self.assertIn("Acme Fintech", out)
        self.assertIn("<https://www.iimjobs.com/j/acme-technical-program-manager-900001|View & apply on iimjobs>", out)
        self.assertIn("₹40–55 LPA", out)
        self.assertIn("12–18 yrs", out)
        self.assertIn(":globe_with_meridians: LinkedIn", out)
        self.assertNotIn("OldIIM", out)   # older than 2 weeks
        self.assertNotIn("JrCo", out)     # junior role scores under 50

    def test_iimjobs_still_posts_when_linkedin_search_blocked(self):
        os.environ["DRY_RUN"] = "1"

        def all_blocked(url, **kw):
            raise P.Blocked("HTTP 429")
        with mock.patch.object(P, "get", all_blocked), mock.patch.object(P, "STATE", Path("/tmp/none/seen.json")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                P.main()   # must not sys.exit(2): iimjobs has results
        out = buf.getvalue()
        self.assertIn("Acme Fintech", out)
        self.assertIn("LinkedIn search was rate-limited", out)


if __name__ == "__main__":
    unittest.main()
