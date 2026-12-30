from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from projects.models import Project, ProjectStage, StageEvent, VisitRequest
from projects.services import CANCEL_EVENT_PREFIX

from .brief_testing import jdate, make_manager, make_party, make_project, make_stage


def _ago(days):
    return timezone.now() - timedelta(days=days)


class DateFilterTests(TestCase):
    def setUp(self):
        self.manager = make_manager("b_dates")
        self.client.force_login(self.manager)
        self.today = timezone.localdate()

    def _project(self, name, *, age, status=Project.Status.IN_PROGRESS):
        project = make_project(name, created_by=self.manager, status=status)
        Project.objects.filter(pk=project.pk).update(created_at=_ago(age))
        return project

    def _check(self, url, params, *, shows, hides):
        response = self.client.get(url, params)
        self.assertContains(response, shows)
        self.assertNotContains(response, hides)

    def _from(self, prefix, key, days=5):
        return {f"{prefix}ffrom_{key}": jdate(self.today - timedelta(days=days))}

    def test_project_tables(self):
        self._project("رکورد-تازه", age=1)
        self._project("رکورد-کهنه", age=40)
        for name, prefix in (("projects:list_table", "pj_"),
                             ("finance:accounting_projects_table", "ap_"),
                             ("projects:dashboard_my_projects_table", "pr_")):
            with self.subTest(name):
                url = reverse(name)
                self._check(url, self._from(prefix, "date"), shows="رکورد-تازه", hides="رکورد-کهنه")
                until = {f"{prefix}fto_date": jdate(self.today - timedelta(days=20))}
                self._check(url, until, shows="رکورد-کهنه", hides="رکورد-تازه")

    def _held(self, name, *, created_age, event_age, status, stage_status, comment):
        project = self._project(name, age=created_age, status=status)
        stage = make_stage(project, status=stage_status)
        event = StageEvent.objects.create(stage=stage, from_status="in_progress",
                                          to_status=stage_status, comment=comment)
        StageEvent.objects.filter(pk=event.pk).update(created_at=_ago(event_age))

    def test_suspended_table_both_ranges(self):
        common = {"status": Project.Status.IN_PROGRESS,
                  "stage_status": ProjectStage.Status.SUSPENDED, "comment": "تعلیق"}
        self._held("معلق-الف", created_age=40, event_age=1, **common)
        self._held("معلق-ب", created_age=1, event_age=40, **common)
        url = reverse("dashboard:suspended_table")
        self._check(url, self._from("hs_", "since"), shows="معلق-الف", hides="معلق-ب")
        self._check(url, self._from("hs_", "created"), shows="معلق-ب", hides="معلق-الف")

    def test_cancelled_table_both_ranges(self):
        common = {"status": Project.Status.CANCELLED, "stage_status": ProjectStage.Status.DONE,
                  "comment": f"{CANCEL_EVENT_PREFIX}: آزمایش"}
        self._held("لغو-الف", created_age=40, event_age=1, **common)
        self._held("لغو-ب", created_age=1, event_age=40, **common)
        url = reverse("dashboard:cancelled_table")
        self._check(url, self._from("hc_", "cancelled"), shows="لغو-الف", hides="لغو-ب")
        self._check(url, self._from("hc_", "created"), shows="لغو-ب", hides="لغو-الف")

    def test_visit_requests_filter_both_dates(self):
        party = make_party("متقاضی")
        for name, visit_in, age in (("بازدید-الف", 1, 40), ("بازدید-ب", 30, 1)):
            visit = VisitRequest.objects.create(
                party=party, project_name=name, visit_date=self.today + timedelta(days=visit_in))
            VisitRequest.objects.filter(pk=visit.pk).update(created_at=_ago(age))
        url = reverse("projects:visit_requests_table")
        window = {"vr_ffrom_date": jdate(self.today),
                  "vr_fto_date": jdate(self.today + timedelta(days=5))}
        self._check(url, window, shows="بازدید-الف", hides="بازدید-ب")
        self._check(url, self._from("vr_", "created"), shows="بازدید-ب", hides="بازدید-الف")
        page = self.client.get(url)
        self.assertContains(page, 'aria-label="تاریخ بازدید"')
        self.assertContains(page, 'aria-label="تاریخ ثبت"')
