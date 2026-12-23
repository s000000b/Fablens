from django.contrib import admin

from .models import Lot, ProcessStep, Wafer


@admin.register(ProcessStep)
class ProcessStepAdmin(admin.ModelAdmin):
    list_display = ("code", "name")


@admin.register(Lot)
class LotAdmin(admin.ModelAdmin):
    list_display = ("lot_name", "wafer_count", "avg_yield")
    search_fields = ("lot_name",)


@admin.register(Wafer)
class WaferAdmin(admin.ModelAdmin):
    list_display = ("id", "lot", "wafer_index", "failure_type", "yield_rate", "defect_count", "split")
    list_filter = ("failure_type", "split")
    search_fields = ("lot__lot_name",)
    list_select_related = ("lot",)
    exclude = ("map_data", "feature_vector")  # 큰 JSON은 관리자 화면에서 숨김
