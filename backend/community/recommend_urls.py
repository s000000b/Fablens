"""사례 추천 주소 (WBS 2.8). community/urls.py 와 따로 두어 충돌을 피한다."""
from django.urls import path

from .recommend_views import PersonalizedReportView, RelatedReportView

urlpatterns = [
    path("recommendations/reports/", PersonalizedReportView.as_view(), name="report-recommendations"),
    path("reports/<int:pk>/related/", RelatedReportView.as_view(), name="report-related"),
]
