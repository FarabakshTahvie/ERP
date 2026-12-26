from django import forms
from django.contrib import admin
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline
from utils.admin_helpers import jalali_column, JalaliAdminMixin
from . import media as catalog_media
from .models import ItemCategory, Item, Service, ServiceBOM, MarginRule


class ItemCategoryForm(forms.ModelForm):
    class Meta:
        model = ItemCategory
        fields = ("name", "parent", "logo")

    def clean_parent(self):
        parent = self.cleaned_data.get("parent")
        node, seen = parent, set()
        while node is not None and node.pk not in seen:
            if self.instance.pk and node.pk == self.instance.pk:
                raise forms.ValidationError("یک دسته نمی‌تواند زیرمجموعه‌ی خودش یا زیردسته‌هایش باشد.")
            seen.add(node.pk)
            node = node.parent
        return parent

    def clean_logo(self):
        logo = self.cleaned_data.get("logo")
        if not logo or "logo" not in self.changed_data:
            return logo
        try:
            return catalog_media.prepare_category_logo(logo)
        except ValueError as e:
            raise forms.ValidationError(str(e))


@admin.register(ItemCategory)
class ItemCategoryAdmin(JalaliAdminMixin, ModelAdmin):
    form = ItemCategoryForm
    list_display = ('id', 'name', 'parent', 'logo_preview')
    search_fields = ('name',)

    @admin.display(description="لوگو")
    def logo_preview(self, obj):
        if not obj.logo:
            return "—"
        return format_html('<img src="{}" alt="" style="width:32px;height:32px;object-fit:contain">', obj.logo.url)

    def save_model(self, request, obj, form, change):
        old = ""
        if change and "logo" in form.changed_data:
            old = ItemCategory.objects.filter(pk=obj.pk).values_list("logo", flat=True).first() or ""
        super().save_model(request, obj, form, change)
        if old and old != (obj.logo.name or ""):
            transaction.on_commit(lambda: default_storage.delete(old))


@admin.register(Item)
class ItemAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'name', 'item_type', 'unit', 'category', 'moving_average_cost', 'current_stock', 'show_to_clients', 'is_active')
    list_filter = ('item_type', 'unit', 'category', 'show_to_clients', 'is_active')
    search_fields = ('name',)
    readonly_fields = ('moving_average_cost',)
    fields = ('name', 'item_type', 'category', 'unit', 'specs', 'reorder_point', 'responsible_user', 'show_to_clients', 'description', 'showcase_price', 'moving_average_cost', 'is_active')


class ServiceBOMInline(JalaliAdminMixin, TabularInline):
    model = ServiceBOM
    extra = 0
    autocomplete_fields = ("item",)


@admin.register(Service)
class ServiceAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'name', 'parent', 'unit', 'show_to_clients', 'is_active')
    list_filter = ('is_active', 'show_to_clients')
    search_fields = ('name', 'code')
    inlines = [ServiceBOMInline]
    exclude = ('cover', 'cover_thumb')


@admin.register(MarginRule)
class MarginRuleAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'scope', 'item', 'category', 'value_type', 'value', 'jalali_valid_from', 'jalali_valid_to', 'priority')
    list_filter = ('scope', 'value_type')

    jalali_valid_from = jalali_column('valid_from', 'معتبر از')
    jalali_valid_to = jalali_column('valid_to', 'معتبر تا')
