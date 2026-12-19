from django.contrib import admin
from import_export.admin import ImportExportMixin

from .models import Item
from .models import ItemImage
from .models import LendingClosure
from .models import LendingPause
from .models import LendingTimeSlot
from .models import Loan
from .models import LoanComment
from .models import LoanLine


class ItemImageInline(admin.TabularInline):
    model = ItemImage
    extra = 0


@admin.register(Item)
class ItemAdmin(ImportExportMixin, admin.ModelAdmin):
    list_display = ["id", "name", "quantity", "daily_rate", "managers_only"]
    list_filter = ["managers_only"]
    search_fields = ["id", "name"]
    ordering = ["name"]
    inlines = [ItemImageInline]


class LoanLineInline(admin.TabularInline):
    model = LoanLine
    extra = 0
    autocomplete_fields = ["item"]


class LoanCommentInline(admin.TabularInline):
    model = LoanComment
    extra = 0
    autocomplete_fields = ["user"]


@admin.register(Loan)
class LoanAdmin(ImportExportMixin, admin.ModelAdmin):
    list_display = [
        "id",
        "organization",
        "user",
        "status",
        "pickup_from",
        "return_until",
        "invoice_number",
        "created",
    ]
    list_filter = ["status", "pickup_from"]
    search_fields = [
        "id",
        "slug",
        "organization__name",
        "user__email",
        "invoice_number",
    ]
    autocomplete_fields = ["organization", "user"]
    readonly_fields = ["uuid", "slug", "created", "updated"]
    ordering = ["-created"]
    inlines = [LoanLineInline, LoanCommentInline]


@admin.register(LendingTimeSlot)
class LendingTimeSlotAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "slot_type",
        "weekday",
        "start_time",
        "end_time",
        "is_active",
    ]
    list_filter = ["slot_type", "is_active"]
    ordering = ["slot_type", "weekday"]


@admin.register(LendingClosure)
class LendingClosureAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "message",
        "start_date",
        "end_date",
        "days_of_week",
        "is_active",
    ]
    list_filter = ["is_active"]
    search_fields = ["id", "message"]
    ordering = ["id"]


@admin.register(LendingPause)
class LendingPauseAdmin(admin.ModelAdmin):
    list_display = ["id", "message", "is_active", "updated"]
    list_filter = ["is_active"]
    search_fields = ["id", "message"]
    ordering = ["id"]
