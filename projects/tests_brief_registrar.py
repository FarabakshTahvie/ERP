from django.test import TestCase
from django.urls import reverse

from projects.models import Project, StageKind
from utils.jalali import jalali_str

from .brief_testing import after_marker, make_employee, make_manager, make_project, make_stage


class RegistrationInfoTests(TestCase):
    def setUp(self):
        self.manager = make_manager("b_mgr")
        self.creator = make_employee("b_creator", "پذیرش", first_name="سارا", last_name="محمدی")
        self.worker = make_employee("b_worker")
        self.project = make_project("پروژه‌ی ثبت", created_by=self.creator)
        make_stage(self.project, kind=StageKind.VISIT, title="بازدید", assigned_to=self.worker)
        self.url = reverse("projects:staff_project_overview", args=[self.project.pk])

    def test_visible_to_manager_creator_and_technician(self):
        self.project.refresh_from_db()
        stamp = jalali_str(self.project.created_at, fmt="%Y/%m/%d %H:%M")
        for user in (self.manager, self.creator, self.worker):
            with self.subTest(user.username):
                self.client.force_login(user)
                block = after_marker(self.client.get(self.url), "data-project-registration")
                self.assertIn("سارا محمدی", block)
                self.assertIn(stamp, block)

    def test_missing_creator(self):
        Project.objects.filter(pk=self.project.pk).update(created_by=None)
        self.client.force_login(self.manager)
        block = after_marker(self.client.get(self.url), "data-project-registration")
        self.assertIn("ثبت نشده", block)
