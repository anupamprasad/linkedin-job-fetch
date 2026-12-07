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


def fake_get(url):
    if "seeMoreJobPostings" in url:
        return BeautifulSoup(f"<ul>{CARDS}</ul>" if "start=0" in url else "<ul></ul>", "html.parser")
    jid = url.rsplit("/", 1)[-1]
    return BeautifulSoup(PAGES.get(jid, DETAIL.format("Agile Jira stakeholders program management")), "html.parser")


class TestPublic(unittest.TestCase):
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

        def blocked_details(url):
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


if __name__ == "__main__":
    unittest.main()
