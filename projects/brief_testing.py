"""داده‌ی مشترک تست‌های این فاز. نامش با test شروع نمی‌شود تا به‌عنوان تست کشف نشود."""
from itertools import count

from accounts.models import User
from catalog.models import Service
from core.models import Party, Specialty
from projects.models import Project, ProjectStage, StageKind, WorkflowStepTemplate, WorkflowTemplate
from utils.jalali import jalali_str

PASSWORD = "Brief-pass-12345"
_seq = count(1)


def make_party(name, **extra):
    n = next(_seq)
    extra.setdefault("is_partner", True)
    extra.setdefault("phone_number", f"0935{n:07d}")
    return Party.objects.create(name=name, entity_type=Party.EntityType.COMPANY,
                                company_registration_number=f"77{n:06d}", **extra)


def make_manager(username, **extra):
    return User.objects.create_user(username=username, password=PASSWORD, role=User.Role.ADMIN, **extra)


def make_employee(username, *specialties, **extra):
    user = User.objects.create_user(username=username, password=PASSWORD, role=User.Role.EMPLOYEE, **extra)
    for name in specialties:
        user.specialties.add(Specialty.objects.get_or_create(name=name)[0])
    return user


def make_project(name, *, partner=None, owner=None, created_by=None, status=Project.Status.IN_PROGRESS):
    partner = partner or make_party(f"شریک {next(_seq)}")
    return Project.objects.create(name=name, partner=partner, owner=owner,
                                  created_by=created_by, status=status)


def make_stage(project, *, order=1, title="مرحله", kind=StageKind.GENERIC,
               status=ProjectStage.Status.IN_PROGRESS, step=None, **extra):
    if project.workflow_template is None:
        project.workflow_template = WorkflowTemplate.objects.create(name=f"قالب تست {project.pk}")
        project.save(update_fields=["workflow_template"])
    step_template = WorkflowStepTemplate.objects.create(
        template=project.workflow_template, order=order, title=title, kind=kind, **(step or {}))
    return ProjectStage.objects.create(project=project, step_template=step_template, order=order,
                                       title=title, kind=kind, status=status, **extra)


def make_service():
    return Service.objects.create(name=f"خدمت تست {next(_seq)}")


def jdate(day):
    """تاریخ شمسی با رقم لاتین، برای پارامتر فیلتر و ورودی فرم."""
    return jalali_str(day, fmt="%Y/%m/%d", persian=False)


def after_marker(response, marker, length=2500):
    """تکه‌ی HTML بعد از نشانه؛ تا نام کاربر در هدر صفحه با متن بلوک اشتباه نشود."""
    html = response.content.decode()
    if marker not in html:
        raise AssertionError(f"نشانه‌ی {marker} در صفحه نیست.")
    return html.split(marker, 1)[1][:length]
