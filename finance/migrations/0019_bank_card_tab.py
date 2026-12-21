import django.db.models.deletion
from django.db import migrations, models


LOCKED_TABS = (
    ("farabakhsh", "فرابخش", 0, True),
    ("staff", "نیروها", 1, False),
)


def seed_locked_tabs(apps, schema_editor):
    """تب‌های ثابتِ «فرابخش» و «نیروها» (همان کلیدهای قبلی کارت‌ها)."""
    Tab = apps.get_model("finance", "BankCardTab")
    for key, title, order, is_public in LOCKED_TABS:
        Tab.objects.get_or_create(key=key, defaults={
            "title": title, "order": order, "is_public": is_public, "is_locked": True,
        })


def move_cards_to_tabs(apps, schema_editor):
    """کارت‌های موجود به تبِ هم‌کلیدشان منتقل می‌شوند؛ کلید ناشناخته ← تبِ «فرابخش»."""
    Tab = apps.get_model("finance", "BankCardTab")
    Card = apps.get_model("finance", "BankCard")
    tabs = {t.key: t for t in Tab.objects.all()}
    fallback = tabs.get("farabakhsh") or Tab.objects.first()
    for card in Card.objects.all().iterator():
        card.category_tab = tabs.get(card.category, fallback)
        card.save(update_fields=["category_tab"])


class Migration(migrations.Migration):

    dependencies = [
        ("finance", "0018_alter_invoiceline_unit"),
    ]

    operations = [
        migrations.CreateModel(
            name="BankCardTab",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.SlugField(max_length=32, unique=True, verbose_name="کلید")),
                ("title", models.CharField(error_messages={"blank": "عنوان تب را بنویسید.",
                                                          "unique": "تبی با همین عنوان ساخته شده است."},
                                           max_length=60, unique=True, verbose_name="عنوان")),
                ("is_public", models.BooleanField(default=False, verbose_name="نمایش به مشتری")),
                ("is_locked", models.BooleanField(default=False, verbose_name="تبِ ثابت")),
                ("order", models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب نمایش")),
            ],
            options={
                "verbose_name": "تبِ کارت‌های بانکی",
                "verbose_name_plural": "تب‌های کارت‌های بانکی",
                "ordering": ["-is_locked", "order", "id"],
            },
        ),
        migrations.RunPython(seed_locked_tabs, migrations.RunPython.noop),
        migrations.AddField(
            model_name="bankcard",
            name="category_tab",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT,
                                    related_name="cards", to="finance.bankcardtab", verbose_name="تب"),
        ),
        migrations.RunPython(move_cards_to_tabs, migrations.RunPython.noop),
        migrations.RemoveField(model_name="bankcard", name="category"),
        migrations.RenameField(model_name="bankcard", old_name="category_tab", new_name="category"),
        migrations.AlterField(
            model_name="bankcard",
            name="category",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                    related_name="cards", to="finance.bankcardtab", verbose_name="تب"),
        ),
    ]
