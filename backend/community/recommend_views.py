from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from fab.models import Wafer

from . import recommend
from .models import CaseReport


class RecommendedReportSerializer(serializers.ModelSerializer):
    """추천 카드용 요약 (목록 화면 카드와 같은 정보 + 점수·추천 이유)."""

    author = serializers.SerializerMethodField()
    process_step = serializers.CharField(source="process_step.name", default=None)
    like_count = serializers.IntegerField()
    comment_count = serializers.IntegerField()

    class Meta:
        model = CaseReport
        fields = ["id", "title", "failure_type", "process_step", "wafer", "author",
                  "like_count", "comment_count", "created_at"]

    def get_author(self, obj):
        return {"id": obj.author_id, "username": obj.author.username, "nickname": obj.author.nickname}


def _limit(request, default, maximum=20):
    try:
        return max(1, min(int(request.query_params.get("limit", default)), maximum))
    except ValueError:
        return default


def _render(items):
    return [RecommendedReportSerializer(r).data | {"score": s, "reasons": why} for r, s, why in items]


class PersonalizedReportView(APIView):
    """GET /recommendations/reports/?wafer=<웨이퍼 id>&limit=6
    로그인: 관심 공정·활동 이력 반영 / 비로그인: 같은 패턴 + 인기순 (FR-10, 웨이퍼 상세의 관련 사례 FR-11)
    """

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        context_type = None
        wafer_id = request.query_params.get("wafer")
        if wafer_id:
            wafer = get_object_or_404(Wafer, pk=wafer_id)
            context_type = wafer.failure_type
        items = recommend.personalized(request.user, context_type, _limit(request, 6))
        return Response({
            "personalized": request.user.is_authenticated,
            "context_failure_type": context_type,
            "results": _render(items),
        })


class RelatedReportView(APIView):
    """GET /reports/<id>/related/?limit=5 — 사례 상세 하단 관련 사례 (FR-11)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        report = get_object_or_404(CaseReport, pk=pk)
        return Response({"base": {"id": report.id, "failure_type": report.failure_type},
                         "results": _render(recommend.related(report, _limit(request, 5)))})
