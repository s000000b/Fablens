from django.contrib import admin

from .models import AIReport


@admin.register(AIReport)
class AIReportAdmin(admin.ModelAdmin):
    list_display = ("id", "wafer", "prompt_version", "model_name", "total_tokens", "requested_by", "created_at")
    list_filter = ("prompt_version", "model_name")
    readonly_fields = ("input_snapshot", "output")
