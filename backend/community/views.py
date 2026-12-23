from django.db.models import BooleanField, Count, Exists, F, OuterRef, Value
from django.shortcuts import get_object_or_404
from django_filters import rest_framework as filters
from rest_framework import generics, status
from rest_framework.filters import SearchFilter
from rest_framework.permissions import (
    SAFE_METHODS,
    BasePermission,
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CaseReport, Comment
from .serializers import CaseReportSerializer, CaseReportSummarySerializer, CommentSerializer


class IsAuthorOrReadOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or obj.author_id == request.user.pk


class CaseReportFilter(filters.FilterSet):
    step = filters.NumberFilter(field_name="process_step_id")

    class Meta:
        model = CaseReport
        fields = ("failure_type", "step")


class CaseReportListView(generics.ListCreateAPIView):
    queryset = (
        CaseReport.objects.select_related("author")
        .annotate(like_count=Count("like_users"))
        .order_by("-created_at", "-id")
    )
    filter_backends = [filters.DjangoFilterBackend, SearchFilter]
    filterset_class = CaseReportFilter
    search_fields = ("title", "symptom", "analysis", "root_cause", "action", "result")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CaseReportSerializer
        return CaseReportSummarySerializer

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class CaseReportDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CaseReportSerializer
    filter_backends = []
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        liked = bookmarked = Value(False, output_field=BooleanField())
        if user.is_authenticated:
            liked = Exists(user.liked_reports.filter(id=OuterRef("pk")))
            bookmarked = Exists(user.bookmarked_reports.filter(id=OuterRef("pk")))
        return CaseReport.objects.select_related("author", "wafer").annotate(
            like_count=Count("like_users", distinct=True),
            bookmark_count=Count("bookmark_users", distinct=True),
            is_liked=liked,
            is_bookmarked=bookmarked,
        )

    def retrieve(self, request, *args, **kwargs):
        report = self.get_object()
        if request.method == "GET":
            CaseReport.objects.filter(pk=report.pk).update(view_count=F("view_count") + 1)
            report.refresh_from_db(fields=["view_count"])
        return Response(self.get_serializer(report).data)


class ReportReactionView(APIView):
    permission_classes = [IsAuthenticated]
    relation_name = ""
    count_field = ""
    state_field = ""

    def get_relation(self, pk):
        report = get_object_or_404(CaseReport, pk=pk)
        return getattr(report, self.relation_name)

    def post(self, request, pk):
        relation = self.get_relation(pk)
        relation.add(request.user)
        return Response(
            {self.state_field: True, self.count_field: relation.count()},
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, pk):
        self.get_relation(pk).remove(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommentListView(generics.ListCreateAPIView):
    serializer_class = CommentSerializer
    filter_backends = []

    def get_report(self):
        return get_object_or_404(CaseReport, pk=self.kwargs["report_id"])

    def get_queryset(self):
        return Comment.objects.select_related("author").filter(report=self.get_report())

    def perform_create(self, serializer):
        serializer.save(author=self.request.user, report=self.get_report())


class CommentDetailView(generics.UpdateAPIView, generics.DestroyAPIView):
    serializer_class = CommentSerializer
    filter_backends = []
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    http_method_names = ["patch", "delete", "options"]
    lookup_url_kwarg = "comment_id"

    def get_queryset(self):
        return Comment.objects.select_related("author").filter(report_id=self.kwargs["report_id"])
