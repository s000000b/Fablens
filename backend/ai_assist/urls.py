from django.urls import path

from . import views

urlpatterns = [
    path("wafers/<int:wafer_id>/ai-reports/", views.WaferAIReportView.as_view(), name="wafer-ai-reports"),
    path("ai/report-drafts/", views.ReportDraftView.as_view(), name="ai-report-drafts"),
]
