import shutil
import tempfile
from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from dashboard.services import active_stages_qs, stale_stages
from projects.models import FileGroup, Project, ProjectFile, ProjectStage, StageEvent, StageKind
from projects.services import FILE_DELETE_EVENT_PREFIX, suspend_stage, suspended_stage_reasons
from projects.stage_ops import add_stage_file, create_group, delete_stage_file

from .brief_testing import make_employee, make_manager, make_project, make_stage

S = ProjectStage.Status


class StageFileDeleteTests(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

        self.manager = make_manager("f_manager")
        self.tech = make_employee("f_tech")
        self.creator = make_employee("f_creator", "پذیرش")
        self.candidate = make_employee("f_candidate")
        self.outsider = make_employee("f_outsider")
        self.project = make_project("پروژه‌ی فایل", created_by=self.creator)
        self.stage = make_stage(self.project, title="طراحی", kind=StageKind.DESIGN_INITIAL,
                                assigned_to=self.tech)
        self.stage.candidate_users.add(self.candidate)

    # --- کمکی‌ها ---
    def _upload(self, stage=None, name="plan.dwg", **extra):
        return add_stage_file(stage=stage or self.stage, uploaded=SimpleUploadedFile(name, b"data"),
                              uploader=self.manager, **extra)

    def _delete(self, record, actor):
        with self.captureOnCommitCallbacks(execute=True):
            return delete_stage_file(file_id=record.pk, actor=actor)

    def _set(self, status):
        ProjectStage.objects.filter(pk=self.stage.pk).update(status=status)

    def _delete_url(self, record):
        return reverse("projects:stage_file_delete", args=[record.pk])

    def _page(self):
        return reverse("projects:staff_project_overview", args=[self.project.pk])

    def _gcode(self):
        return make_stage(self.project, order=2, title="جی‌کد", kind=StageKind.GCODE,
                          assigned_to=self.tech)

    # --- دسترسی و فایل فیزیکی ---
    def test_delete_removes_record_and_physical_file(self):
        record = self._upload()
        path = record.file.name
        self.assertTrue(default_storage.exists(path))
        self._delete(record, self.tech)
        self.assertFalse(ProjectFile.objects.filter(pk=record.pk).exists())
        self.assertFalse(default_storage.exists(path))

    def test_file_stays_until_commit(self):
        record = self._upload()
        path = record.file.name
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            delete_stage_file(file_id=record.pk, actor=self.tech)
        self.assertTrue(default_storage.exists(path))
        self.assertEqual(len(callbacks), 1)

    def test_rollback_keeps_record_and_file(self):
        record = self._upload()
        path, pk = record.file.name, record.pk
        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(RuntimeError), transaction.atomic():
                delete_stage_file(file_id=pk, actor=self.tech)
                raise RuntimeError
        self.assertTrue(ProjectFile.objects.filter(pk=pk).exists())
        self.assertTrue(default_storage.exists(path))

    def test_open_statuses_allow_stage_people(self):
        for status in (S.PENDING, S.IN_PROGRESS, S.WAITING_APPROVAL, S.REJECTED, S.SUSPENDED):
            for actor in (self.tech, self.creator, self.manager):
                with self.subTest(status=status, actor=actor.username):
                    self._set(S.IN_PROGRESS)
                    record = self._upload()
                    self._set(status)
                    self._delete(record, actor)
                    self.assertFalse(ProjectFile.objects.filter(stage=self.stage).exists())

    def test_done_stage_is_manager_only(self):
        record = self._upload()
        self._set(S.DONE)
        for actor in (self.tech, self.creator):
            with self.assertRaises(ValueError):
                delete_stage_file(file_id=record.pk, actor=actor)
        self.assertTrue(default_storage.exists(record.file.name))
        self._delete(record, self.manager)
        self.assertFalse(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_cancelled_project_is_manager_only(self):
        record = self._upload()
        Project.objects.filter(pk=self.project.pk).update(status=Project.Status.CANCELLED)
        with self.assertRaises(ValueError):
            delete_stage_file(file_id=record.pk, actor=self.tech)
        self._delete(record, self.manager)

    def test_second_delete_reports_missing_file(self):
        record = self._upload()
        pk = record.pk
        self._delete(record, self.tech)
        with self.assertRaises(ValueError):
            delete_stage_file(file_id=pk, actor=self.tech)

    # --- ویو ---
    def test_view_requires_post_and_returns_to_stage(self):
        record = self._upload()
        url = self._delete_url(record)
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get(url).status_code, 405)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url)
        self.assertRedirects(response, f"{self._page()}#stage-{self.stage.pk}",
                             fetch_redirect_response=False)
        self.assertFalse(ProjectFile.objects.filter(stage=self.stage).exists())

    def test_unauthorized_users_cannot_delete(self):
        record = self._upload()
        url = self._delete_url(record)
        self.assertEqual(self.client.post(url).status_code, 302)   # مهمان
        customer = User.objects.create_user(username="f_client", password="x-Pass-12345",
                                            role=User.Role.CLIENT)
        for actor in (self.outsider, self.candidate, customer):
            with self.subTest(actor.username):
                self.client.force_login(actor)
                self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(ProjectFile.objects.filter(pk=record.pk).exists())

    def test_button_follows_permission(self):
        url = self._delete_url(self._upload())
        self.client.force_login(self.tech)
        self.assertContains(self.client.get(self._page()), url)
        self._set(S.DONE)
        self.assertNotContains(self.client.get(self._page()), url)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(self._page()), url)

    # --- گروه‌ها و نسخه‌ها ---
    def test_group_cut_flag_follows_remaining_files(self):
        gcode = self._gcode()
        group = create_group(stage=gcode, title="طبقه‌ی اول", actor=self.tech)
        first = self._upload(gcode, "a.nc", group_id=group.pk, cut_count_raw="2")
        second = self._upload(gcode, "b.nc", group_id=group.pk, cut_count_raw="3")
        FileGroup.objects.filter(pk=group.pk).update(cut_done=True)
        self._delete(first, self.tech)
        self.assertTrue(FileGroup.objects.get(pk=group.pk).cut_done)
        self._delete(second, self.tech)
        self.assertFalse(FileGroup.objects.get(pk=group.pk).cut_done)

    def test_ungrouped_gcode_file_is_listed_and_deletable(self):
        gcode = self._gcode()
        record = ProjectFile.objects.create(
            stage=gcode, file=SimpleUploadedFile("old.nc", b"G0"), kind=ProjectFile.Kind.GCODE,
            original_name="old.nc", is_attachment=True)
        self.client.force_login(self.tech)
        response = self.client.get(self._page())
        self.assertContains(response, "data-ungrouped-file")
        self.assertContains(response, self._delete_url(record))

    def test_previous_version_becomes_current(self):
        def version():
            return ProjectFile.objects.create(
                stage=self.stage, file=SimpleUploadedFile("v.dwg", b"v"), kind=ProjectFile.Kind.DWG)

        first, second = version(), version()
        self._delete(second, self.tech)
        first.refresh_from_db()
        self.assertTrue(first.is_current)

    # --- ردپا ---
    def test_trail_does_not_move_dashboard_clock(self):
        record = self._upload()
        event = StageEvent.objects.create(stage=self.stage, actor=self.manager, comment="شروع طراحی",
                                          from_status=S.IN_PROGRESS, to_status=S.IN_PROGRESS)
        StageEvent.objects.filter(pk=event.pk).update(created_at=timezone.now() - timedelta(days=5))
        before = active_stages_qs().get(pk=self.stage.pk).last_move
        self._delete(record, self.tech)
        self.assertTrue(self.stage.events.filter(
            comment=f"{FILE_DELETE_EVENT_PREFIX}plan.dwg").exists())
        self.assertEqual(active_stages_qs().get(pk=self.stage.pk).last_move, before)
        self.assertIn(self.stage.pk, [s.pk for s in stale_stages(timezone.now())])

    def test_suspend_reason_survives_delete(self):
        record = self._upload()
        suspend_stage(self.stage, actor=self.manager, comment="منتظر قطعه")
        self._delete(record, self.tech)
        self.assertIn("منتظر قطعه", suspended_stage_reasons(self.project)[0]["reason"])
