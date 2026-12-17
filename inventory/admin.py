from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline
from utils.admin_helpers import jalali_column, JalaliAdminMixin
from catalog.models import Item
from .models import Warehouse, Purchase, PurchaseLine, StockLot, StockMovement, Sale, SaleLine, SalePayment


@admin.register(Warehouse)
class WarehouseAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'name', 'is_default')


class PurchaseLineInline(JalaliAdminMixin, TabularInline):
    model = PurchaseLine
    extra = 1


@admin.register(Purchase)
class PurchaseAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'supplier', 'invoice_number', 'jalali_purchased_at')
    list_filter = ('purchased_at',)
    search_fields = ('supplier__name', 'invoice_number')
    readonly_fields = ('jalali_purchased_at', 'jalali_created_at')
    inlines = [PurchaseLineInline]

    jalali_purchased_at = jalali_column('purchased_at', 'تاریخ خرید')
    jalali_created_at = jalali_column('created_at', 'تاریخ ثبت')

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        from .services import receive_stock
        for line in instances:
            if line.item.item_type == Item.ItemType.MANUFACTURED:
                self.message_user(request, f"«{line.item.name}» ساختنی است و خرید نمی‌شود؛ این ردیف ثبت نشد.", level="error")
                continue
            line.save()
            receive_stock(
                item=line.item,
                warehouse=line.warehouse,
                qty=line.qty,
                unit_cost=line.unit_cost,
                received_at=form.instance.purchased_at,
                purchase_line=line,
            )
        formset.save_m2m()


@admin.register(StockLot)
class StockLotAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'item', 'warehouse', 'qty_in', 'qty_remaining', 'unit_cost', 'jalali_received_at')
    list_filter = ('warehouse', 'received_at')
    exclude = ('created_at', 'updated_at')
    readonly_fields = [f.name for f in StockLot._meta.fields if f.name not in ('received_at', 'created_at', 'updated_at')] + ['jalali_received_at', 'jalali_created_at', 'jalali_updated_at']

    jalali_received_at = jalali_column('received_at', 'تاریخ دریافت')
    jalali_created_at = jalali_column('created_at', 'تاریخ ثبت')
    jalali_updated_at = jalali_column('updated_at', 'تاریخ ویرایش')


@admin.register(StockMovement)
class StockMovementAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'item', 'lot', 'movement_type', 'qty', 'unit_cost', 'jalali_created_at')
    list_filter = ('movement_type', 'created_at')
    exclude = ('created_at', 'updated_at')
    readonly_fields = [
        f.name for f in StockMovement._meta.fields
        if f.name not in ('created_at', 'updated_at', 'notes')
    ] + ['jalali_created_at', 'jalali_updated_at']

    jalali_created_at = jalali_column('created_at', 'تاریخ ثبت')
    jalali_updated_at = jalali_column('updated_at', 'تاریخ ویرایش')


class SaleLineInline(JalaliAdminMixin, TabularInline):
    model = SaleLine
    extra = 0


class SalePaymentInline(JalaliAdminMixin, TabularInline):
    model = SalePayment
    extra = 0


@admin.register(Sale)
class SaleAdmin(JalaliAdminMixin, ModelAdmin):
    list_display = ('id', 'number', 'status', 'customer_name', 'customer_phone', 'jalali_sold_at')
    list_filter = ('status',)
    search_fields = ('number', 'customer_name', 'customer_phone')
    inlines = [SaleLineInline, SalePaymentInline]

    jalali_sold_at = jalali_column('sold_at', 'تاریخ فروش')
