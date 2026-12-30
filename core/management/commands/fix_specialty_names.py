from django.core.management.base import BaseCommand
from django.db import transaction

from core.capabilities import specialty_key
from core.management.commands.setup_initial_data import SPECIALTIES
from core.models import Specialty


class Command(BaseCommand):
    help = ("یکسان‌سازی نام تخصص‌های استاندارد (ی و ک عربی، فاصله) و ادغام تکراری‌ها. "
            "بدون --apply فقط گزارش می‌دهد.")

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="تغییرات را اعمال کن")

    @transaction.atomic
    def handle(self, *args, **options):
        apply = options["apply"]
        canonical = {specialty_key(name): name for name in SPECIALTIES}
        groups = {}
        for row in Specialty.objects.order_by("pk"):
            key = specialty_key(row.name)
            if key in canonical:   # تخصص‌های دلخواه مدیر دست نمی‌خورند
                groups.setdefault(key, []).append(row)

        changes = 0
        for key, rows in groups.items():
            wanted = canonical[key]
            keep = next((r for r in rows if r.name == wanted), rows[0])
            for extra in [r for r in rows if r.pk != keep.pk]:
                changes += 1
                self.stdout.write(f"ادغام {extra.name!r} (#{extra.pk}) در #{keep.pk} «{wanted}»")
                if apply:
                    self._move_relations(extra, keep)
                    extra.delete()
            if keep.name != wanted:
                changes += 1
                self.stdout.write(f"تغییر نام #{keep.pk}: {keep.name!r} ← «{wanted}»")
                if apply:
                    Specialty.objects.filter(pk=keep.pk).update(name=wanted)

        if not changes:
            self.stdout.write("نام تخصص‌ها یکدست است.")
        elif not apply:
            self.stdout.write(self.style.WARNING("چیزی تغییر نکرد؛ برای اعمال --apply بدهید."))
        else:
            self.stdout.write(self.style.SUCCESS(f"{changes} تغییر اعمال شد."))

    def _move_relations(self, source, target):
        """کاربران، مرحله‌های قالب و هر رابطه‌ی دیگرِ تخصص تکراری به تخصص اصلی منتقل می‌شود."""
        for rel in Specialty._meta.related_objects:
            manager = rel.related_model._default_manager
            linked = manager.filter(**{rel.field.name: source})
            if rel.many_to_many:
                for obj in list(linked):
                    getattr(obj, rel.field.name).add(target)
            else:
                linked.update(**{rel.field.name: target})
