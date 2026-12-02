import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import scoring as S  # noqa: E402


def page(company, title, head_line, mode, desc):
    return (f"Home\nMy Network\nJobs\nTry Premium for ₹0\n\n{company}\n\n{title}\n\n{head_line}\n\n"
            f"Promoted by hirer · Responses managed off LinkedIn\n\n{mode}\nFull-time\nApply\nSave\n"
            f"Use AI to assess how you fit\n\nAbout the job\n\n{desc}\n\nSet alert for similar jobs\n")


EY = page("EY", "Tech S and T-Technical Program Manager-GDSF02",
          "Noida, Uttar Pradesh, India · 3 days ago · 77 people clicked apply", "On-site",
          "Experience - 10-12 years. 12+ years in IT with 5+ years of program leadership. "
          "Own program management, roadmap, milestones and sprint planning in Agile/Scrum, Jira and Azure DevOps. "
          "Manage stakeholders, vendor coordination and financial tracking. Drive CI/CD, cloud, API and "
          "microservices delivery, QA and dashboards. Lead AI-enabled initiatives and risk management.")
COGNIZANT = page("Cognizant", "Technical Project Manager",
                 "Noida, Uttar Pradesh, India · Reposted 3 days ago · Over 100 people clicked apply", "Hybrid",
                 "Minimum of 12 years of experience. Strong .NET Core background with code reviews. "
                 "Run Agile sprint planning, manage stakeholders and vendor risks, cloud and API-first delivery.")
VECMOCON = page("Vecmocon Technologies", "Technical Project Manager",
                "Noida, Uttar Pradesh, India · 2 months ago · Over 100 people clicked apply", "On-site",
                "2–3 years of experience in embedded and firmware hardware projects. Jira, project management, "
                "vendor coordination, stakeholder updates and KPIs.")
SPINNY = page("Spinny", "Program Manager", "Gurugram, Haryana, India · 2 weeks ago · 40 applicants", "On-site",
              "5+ years of experience. A B.Tech in Automotive/Mechanical Engineering. Program management of "
              "supply quality, cross-functional stakeholders, metrics and automation.")


def full(body, title):
    d = S.parse_detail(body, f"(1) {title} | LinkedIn")
    d.update(S.score_job(d))
    return d


class TestParsing(unittest.TestCase):
    def test_age(self):
        self.assertEqual(S.parse_age_days("Posted 2 weeks ago"), 14)
        self.assertEqual(S.parse_age_days("3 weeks ago"), 21)
        self.assertEqual(S.parse_age_days("15 hours ago"), 0)
        self.assertEqual(S.parse_age_days("1 month ago"), 30)
        self.assertIsNone(S.parse_age_days("no date here"))

    def test_experience(self):
        self.assertEqual(S.parse_experience("10-12 years")[0], "10–12 yrs")
        self.assertEqual(S.parse_experience("5+ years and 7+ years")[0], "7+ yrs")
        self.assertEqual(S.parse_experience("minimum of 12 years of experience")[0], "12+ yrs")
        self.assertEqual(S.parse_experience("2–3 years")[1:], (2, 3))
        self.assertEqual(S.parse_experience("senior role")[0], "Not specified")

    def test_salary(self):
        self.assertEqual(S.parse_salary("3.5M INR/yr - 5M INR/yr"), "3.5M INR/yr – 5M INR/yr")
        self.assertEqual(S.parse_salary("Try Premium for ₹0"), "Not disclosed")
        self.assertIn("LPA", S.parse_salary("CTC ₹28-38 LPA"))
        self.assertEqual(S.parse_salary("competitive salary"), "Not disclosed")

    def test_detail_fields(self):
        d = S.parse_detail(COGNIZANT, "(1) Technical Project Manager | Cognizant | LinkedIn")
        self.assertEqual((d["title"], d["company"]), ("Technical Project Manager", "Cognizant"))
        self.assertEqual(d["location"], "Noida, Uttar Pradesh, India")
        self.assertEqual(d["work_mode"], "Hybrid")
        self.assertEqual(d["posted"], "Reposted 3 days ago")
        self.assertEqual(d["age_days"], 3)
        self.assertEqual(d["salary"], "Not disclosed")  # "₹0" in the header must not count


class TestScoring(unittest.TestCase):
    def test_ey_is_strong(self):
        j = full(EY, "Tech S and T-Technical Program Manager-GDSF02 | EY")
        self.assertGreaterEqual(j["score"], 85)
        self.assertEqual(j["experience"], "10–12 yrs")
        self.assertTrue(j["local_or_remote"])

    def test_cognizant_partial_with_net_gap(self):
        j = full(COGNIZANT, "Technical Project Manager | Cognizant")
        self.assertTrue(50 <= j["score"] < 85)
        self.assertIn(".NET", j["gaps"])

    def test_vecmocon_dropped(self):
        j = full(VECMOCON, "Technical Project Manager | Vecmocon Technologies")
        self.assertLess(j["score"], 50)

    def test_spinny_dropped_for_degree_gap(self):
        j = full(SPINNY, "Program Manager | Spinny")
        self.assertLess(j["score"], 50)
        self.assertIn("automotive degree", j["gaps"])

    def test_noida_and_remote_outrank_other_cities(self):
        base = {"title": "Technical Program Manager", "description": "agile jira stakeholder", "exp_min": 10, "exp_max": 12}
        noida = S.score_job({**base, "location": "Noida, India", "work_mode": "On-site"})["score"]
        remote = S.score_job({**base, "location": "India", "work_mode": "Remote"})["score"]
        gurugram = S.score_job({**base, "location": "Gurugram, India", "work_mode": "On-site"})["score"]
        pune = S.score_job({**base, "location": "Pune, India", "work_mode": "On-site"})["score"]
        self.assertEqual(noida, remote)
        self.assertGreater(noida, gurugram)
        self.assertGreater(gurugram, pune)


class TestSlack(unittest.TestCase):
    def test_message_layout(self):
        jobs = [full(EY, "Tech S and T-Technical Program Manager-GDSF02 | EY"),
                full(COGNIZANT, "Technical Project Manager | Cognizant")]
        for j, i in zip(jobs, ("1", "2")):
            j["url"] = f"https://www.linkedin.com/jobs/view/{i}/"
        msg = S.format_slack(jobs, "Wed, 02 Dec 2026", 25, 6)
        self.assertIn("*1. Tech S and T-Technical Program Manager-GDSF02*", msg)
        self.assertIn("<https://www.linkedin.com/jobs/view/1/|View & apply on LinkedIn>", msg)
        self.assertIn("Salary: Not disclosed", msg)
        self.assertIn("skipped 6 older than 2 weeks", msg)
        self.assertLess(msg.index("EY"), msg.index("Cognizant"))


if __name__ == "__main__":
    unittest.main()
