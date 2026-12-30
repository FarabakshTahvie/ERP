import shutil
import tempfile
from itertools import count

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from core.capabilities import can
from core.models import Party, Specialty
from projects.models import (
    Project, ProjectFile, ProjectStage, StageKind, WorkflowStepTemplate, WorkflowTemplate,
)
from projects.stage_ops import add_stage_file, create_group, delete_stage_file, set_group_cut_done
from utils.test_helpers import make_accountant, make_image_file

S = ProjectStage.Status


class AccountantStageUploadTests(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

        self.manager = self._user("u_manager", User.Role.ADMIN)
        self.accountant = make_accountant("u_accountant")
        self.tech = self._user("u_tech", User.Role.EMPLOYEE)
        self.outsider = self._user("u_outsider", User.Role.EMPLOYEE)
        self.warehouse = self._user("u_warehouse", User.Role.EMPLOYEE)
        self.warehouse.specialties.add(Specialty.objects.get_or_create(name="انباردار")[0])
        self.customer = self._user("u_client", User.Role.CLIENT)
        partner = Party.objects.create(name="شریک آپلود", entity_type=Party.EntityType.COMPANY,
                                       company_registration_number="901001", is_partner=True)
        self.template = WorkflowTemplate.objects.create(name="قالب آپلود")
        self.project = Project.objects.create(name="پروژه‌ی آپلود", partner=partner,
                                              workflow_template=self.template,
                                              status=Project.Status.IN_PROGRESS)
        self._order = count(1)

    # --- کمکی‌ها ---
    def _user(self, username, role):
        return User.objects.create_user(username=username, password="pw", role=role)

    def _stage(self, kind=StageKind.GENERIC, status=S.IN_PROGRESS, assigned=None):
        order = next(self._order)
        step = WorkflowStepTemplate.objects.create(template=self.template, order=order,
                                                   title=f"مرحله {order}", kind=kind)
        return ProjectStage.objects.create(project=self.project, step_template=step, order=order,
                                           title=step.title, kind=kind, status=status,
                                           assigned_to=assigned or self.tech)

    def _file(self, name="plan.dwg"):
        return SimpleUploadedFile(name, b"data")

    def _add(self, stage, user, name="plan.dwg", **extra):
        return add_stage_file(stage=stage, uploaded=self._file(name), uploader=user, **extra)

    def _upload_url(self, stage):
        return reverse("projects:stage_file_upload", args=[stage.pk])

    # --- قابلیت ---
    def test_capability_matrix(self):
        for user, expected in ((self.manager, True), (self.accountant, True), (self.tech, False),
                               (self.outsider, False), (self.warehouse, False), (self.customer, False)):
            with self.subTest(user.username):
                self.assertEqual(can(user, "stage_files.upload_any"), expected)

    # --- افزودن ---
    def test_accountant_uploads_in_every_in_progress_kind(self):
        for kind in StageKind.values:
            if kind == StageKind.GCODE:
                continue
            with self.subTest(kind):
                record = self._add(self._stage(kind), self.accountant)
                self.assertEqual(record.uploaded_by, self.accountant)

    def test_accountant_uploads_photo(self):
        record = add_stage_file(stage=self._stage(), uploaded=make_image_file("site.png"),
                                uploader=self.accountant)
        self.assertEqual(record.kind, ProjectFile.Kind.IMAGE)

    def test_accountant_is_limited_to_in_progress(self):
        for status in (S.PENDING, S.WAITING_APPROVAL, S.DONE, S.SUSPENDED, S.REJECTED):
            with self.subTest(status):
                with self.assertRaises(ValueError):
                    self._add(self._stage(status=status), self.accountant)

    def test_cancelled_project_is_blocked(self):
        stage = self._stage()
        Project.objects.filter(pk=self.project.pk).update(status=Project.Status.CANCELLED)
        stage = ProjectStage.objects.get(pk=stage.pk)
        with self.assertRaises(ValueError):
            self._add(stage, self.accountant)

    def test_accountant_creates_group_and_uploads_gcode(self):
        stage = self._stage(StageKind.GCODE)
        group = create_group(stage=stage, title="طبقه‌ی اول", actor=self.accountant)
        record = self._add(stage, self.accountant, "a.nc", group_id=group.pk, cut_count_raw="2")
        self.assertEqual(record.group_id, group.pk)

    def test_upload_view_accepts_accountant(self):
        self.client.force_login(self.accountant)
        response = self.client.post(self._upload_url(self._stage()), {"file": self._file()})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])

    def test_dropzone_is_rendered_only_for_open_stage(self):
        open_stage = self._stage()
        done_stage = self._stage(status=S.DONE)
        self.client.force_login(self.accountant)
        response = self.client.get(reverse("projects:staff_project_overview", args=[self.project.pk]))
        self.assertContains(response, self._upload_url(open_stage))
        self.assertNotContains(response, self._upload_url(done_stage))

    # --- محدودیت‌هایی که نباید تغییر کنند ---
    def test_other_roles_are_still_blocked(self):
        stage = self._stage(StageKind.GCODE)
        for user in (self.outsider, self.warehouse, self.customer):
            with self.subTest(user.username):
                self.client.force_login(user)
                response = self.client.post(self._upload_url(stage), {"file": self._file()})
                self.assertEqual(response.status_code, 403)
                with self.assertRaises(ValueError):
                    create_group(stage=stage, title=f"گروه {user.username}", actor=user)

    def test_accountant_cannot_delete_even_own_upload(self):
        record = self._add(self._stage(), self.accountant)
        with self.assertRaises(ValueError):
            delete_stage_file(file_id=record.pk, actor=self.accountant)
        self.client.force_login(self.accountant)
        response = self.client.post(reverse("projects:stage_file_delete", args=[record.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_done_stage_delete_stays_manager_only(self):
        stage = self._stage()
        record = self._add(stage, self.manager)
        ProjectStage.objects.filter(pk=stage.pk).update(status=S.DONE)
        for user in (self.accountant, self.tech):
            with self.subTest(user.username):
                with self.assertRaises(ValueError):
                    delete_stage_file(file_id=record.pk, actor=user)
        with self.captureOnCommitCallbacks(execute=True):
            delete_stage_file(file_id=record.pk, actor=self.manager)
        self.assertFalse(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_accountant_cannot_tick_cut(self):
        gcode = self._stage(StageKind.GCODE)
        group = create_group(stage=gcode, title="طبقه‌ی دوم", actor=self.manager)
        self._add(gcode, self.manager, "b.nc", group_id=group.pk, cut_count_raw="1")
        ProjectStage.objects.filter(pk=gcode.pk).update(status=S.DONE)
        self._stage(StageKind.CUTTING)
        with self.assertRaisesMessage(ValueError, "ثبت برش"):
            set_group_cut_done(group=group, done=True, actor=self.accountant)
