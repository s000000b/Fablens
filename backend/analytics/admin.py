from django.contrib import admin

from .models import ProcessVariable, SecomSample


@admin.register(SecomSample)
class SecomSampleAdmin(admin.ModelAdmin):
    list_display = ("sample_no", "measured_at", "is_fail")
    list_filter = ("is_fail",)
    exclude = ("features",)  # 590개 값은 관리자 화면에서 숨김


@admin.register(ProcessVariable)
class ProcessVariableAdmin(admin.ModelAdmin):
    list_display = ("index", "is_selected", "importance", "missing_rate", "is_constant", "mean", "ucl", "lcl")
    list_filter = ("is_selected", "is_constant")
    ordering = ("-importance",)
