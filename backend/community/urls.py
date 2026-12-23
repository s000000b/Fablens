from django.urls import path

from .views import (
    CaseReportDetailView,
    CaseReportListView,
    CommentDetailView,
    CommentListView,
    ReportReactionView,
)

urlpatterns = [
    path("reports/", CaseReportListView.as_view(), name="report-list"),
    path("reports/<int:pk>/", CaseReportDetailView.as_view(), name="report-detail"),
    path(
        "reports/<int:pk>/like/",
        ReportReactionView.as_view(
            relation_name="like_users", count_field="like_count", state_field="is_liked"
        ),
        name="report-like",
    ),
    path(
        "reports/<int:pk>/bookmark/",
        ReportReactionView.as_view(
            relation_name="bookmark_users", count_field="bookmark_count", state_field="is_bookmarked"
        ),
        name="report-bookmark",
    ),
    path("reports/<int:report_id>/comments/", CommentListView.as_view(), name="report-comment-list"),
    path(
        "reports/<int:report_id>/comments/<int:comment_id>/",
        CommentDetailView.as_view(),
        name="report-comment-detail",
    ),
]
