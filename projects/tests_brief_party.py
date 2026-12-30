from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from projects.models import ProjectStage

from .brief_testing import make_employee, make_party, make_project, make_stage

TABLES = (
    ("projects:dashboard_my_tasks_table", "mt_"),
    ("projects:dashboard_claimable_table", "cl_"),
    ("projects:dashboard_completed_table", "dn_"),
    ("projects:dashboard_my_projects_table", "pr_"),
)


class DashboardPartyTests(TestCase):
    def setUp(self):
        self.tech = make_employee("b_tech", "پذیرش")
        self.partner = make_party("شریک آلفا")
        self._build("پروژه‌یک", "کارفرمای آلفا")
        self._build("پروژه‌دو", "کارفرمای بتا")
        self.client.force_login(self.tech)

    def _build(self, name, owner_name):
        owner = make_party(owner_name, is_client=True, is_partner=False)
        project = make_project(name, partner=self.partner, owner=owner, created_by=self.tech)
        make_stage(project, order=1, assigned_to=self.tech)
        pool = make_stage(project, order=2)
        pool.candidate_users.add(self.tech)
        make_stage(project, order=3, status=ProjectStage.Status.DONE, assigned_to=self.tech,
                   completed_by=self.tech, completed_at=timezone.now())
        return project

    def test_every_table_shows_the_party_and_searches_it(self):
        for name, prefix in TABLES:
            with self.subTest(name):
                url = reverse(name)
                page = self.client.get(url)
                self.assertContains(page, "کارفرمای آلفا")
                self.assertContains(page, "کارفرمای بتا")
                self.assertNotContains(page, "شریک آلفا")
                found = self.client.get(url, {f"{prefix}q": "کارفرمای بتا"})
                self.assertContains(found, "پروژه‌دو")
                self.assertNotContains(found, "پروژه‌یک")

    def test_partner_is_used_when_there_is_no_owner(self):
        project = make_project("پروژه‌سه", partner=self.partner, created_by=self.tech)
        make_stage(project, assigned_to=self.tech)
        response = self.client.get(reverse("projects:dashboard_my_tasks_table"))
        self.assertContains(response, "شریک آلفا")

    def test_home_my_tasks_tab_shows_party(self):
        self.assertContains(self.client.get(reverse("home")), "کارفرمای آلفا")

    def test_party_column_adds_no_query_per_row(self):
        url = reverse("projects:dashboard_my_tasks_table")
        self.client.get(url)   # گرم‌کردن نشست و ثبت حضور
        with CaptureQueriesContext(connection) as before:
            self.client.get(url)
        for i in range(3):
            self._build(f"پروژه‌ی اضافه {i}", f"کارفرمای اضافه {i}")
        with CaptureQueriesContext(connection) as after:
            self.client.get(url)
        self.assertEqual(len(after), len(before))
