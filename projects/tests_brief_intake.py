from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.capabilities import can, normalize_specialty_name, specialty_key
from core.models import Specialty
from projects.models import Project

from .brief_testing import jdate, make_employee

INTAKE = "پذیرش"
ARABIC_INTAKE = "\u067e\u0630\u064a\u0631\u0634"   # همان «پذیرش» با ي عربی


class IntakeSpecialtyTests(TestCase):
    def setUp(self):
        self.user = make_employee("b_intake", INTAKE)
        self.spec = Specialty.objects.get(name=INTAKE)

    def _dirty(self):
        Specialty.objects.filter(pk=self.spec.pk).update(name=ARABIC_INTAKE)

    def test_normalization_helpers(self):
        self.assertEqual(normalize_specialty_name(f"  {ARABIC_INTAKE} \u200f"), INTAKE)
        self.assertEqual(specialty_key("حساب\u200cدار"), specialty_key("حسابدار"))

    def test_save_stores_persian_letters(self):
        self.spec.name = ARABIC_INTAKE
        self.spec.save()
        self.spec.refresh_from_db()
        self.assertEqual(self.spec.name, INTAKE)

    def test_arabic_yeh_in_database_still_grants_access(self):
        self._dirty()
        for capability in ("projects.create", "visit_requests.manage", "broadcast.use"):
            self.assertTrue(can(self.user, capability), capability)

    def test_pages_are_reachable(self):
        self._dirty()
        self.client.force_login(self.user)
        new_url = reverse("projects:new_project_form")
        self.assertEqual(self.client.get(new_url).status_code, 200)
        search = self.client.get(reverse("projects:new_project_party_search"), {"phone_number": "09120000000"})
        self.assertEqual(search.status_code, 200)
        self.assertContains(self.client.get(reverse("home")), new_url)

    def test_employee_without_specialty_is_still_blocked(self):
        self.client.force_login(make_employee("b_plain"))
        self.assertEqual(self.client.get(reverse("projects:new_project_form")).status_code, 302)

    def test_intake_user_can_submit_a_project(self):
        call_command("setup_initial_data", stdout=StringIO())
        self._dirty()
        self.client.force_login(self.user)
        response = self.client.post(reverse("projects:new_project_submit"), {
            "project_name": "پروژه‌ی پذیرش", "party_name": "مشتری تازه", "phone_number": "09121112233",
            "entity_type": "individual", "roles": ["client"],
            "visit_date": jdate(timezone.localdate() + timedelta(days=3)),
        })
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertTrue(Project.objects.filter(name="پروژه‌ی پذیرش", created_by=self.user).exists())


class FixSpecialtyNamesTests(TestCase):
    def _dirty_user(self):
        user = make_employee("b_dup", "موقت")
        Specialty.objects.filter(name="موقت").update(name=ARABIC_INTAKE)
        return user

    def test_dry_run_changes_nothing(self):
        self._dirty_user()
        call_command("fix_specialty_names", stdout=StringIO())
        self.assertTrue(Specialty.objects.filter(name=ARABIC_INTAKE).exists())

    def test_apply_merges_duplicate_and_moves_users(self):
        user = self._dirty_user()
        canonical, _ = Specialty.objects.get_or_create(name=INTAKE)
        call_command("fix_specialty_names", apply=True, stdout=StringIO())
        self.assertEqual(list(user.specialties.values_list("pk", flat=True)), [canonical.pk])
        self.assertFalse(Specialty.objects.filter(name=ARABIC_INTAKE).exists())
