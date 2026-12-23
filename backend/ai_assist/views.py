from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from fab.models import Wafer

from . import services
from .models import AIReport
from .prompts import PROMPT_VERSION
from .serializers import AIReportSerializer, CauseRequestSerializer, DraftRequestSerializer


class AIThrottleMixin:
    """실제로 AI를 호출할 때만 호출 횟수를 센다 (캐시 응답은 세지 않음). 한도: settings 의 'ai' (NFR-06)."""

    throttle_scope = "ai"

    def check_ai_quota(self, request):
        throttle = ScopedRateThrottle()
        if not throttle.allow_request(request, self):
            raise Throttled(wait=throttle.wait(), detail="오늘 사용할 수 있는 AI 호출 횟수를 모두 사용했습니다.")


class WaferAIReportView(AIThrottleMixin, APIView):
    """GET  /wafers/{id}/ai-reports/  최신 리포트 조회 (없으면 404)
    POST /wafers/{id}/ai-reports/  {"regenerate": false} → 캐시 있으면 200, 새로 만들면 201
    """

    permission_classes = [permissions.IsAuthenticated]

    def _latest(self, wafer):
        model_name = "mock" if services.is_mock() else settings.GMS_MODEL
        return AIReport.objects.filter(
            wafer=wafer, prompt_version=PROMPT_VERSION, model_name=model_name
        ).first()

    def get(self, request, wafer_id):
        wafer = get_object_or_404(Wafer, pk=wafer_id)
        report = self._latest(wafer)
        if not report:
            return Response({"detail": "아직 생성된 리포트가 없습니다."}, status=status.HTTP_404_NOT_FOUND)
        return Response(AIReportSerializer(report).data | {"cached": True})

    def post(self, request, wafer_id):
        wafer = get_object_or_404(Wafer.objects.select_related("lot"), pk=wafer_id)
        req = CauseRequestSerializer(data=request.data)
        req.is_valid(raise_exception=True)
        cached = self._latest(wafer)
        if cached and not req.validated_data["regenerate"]:
            return Response(AIReportSerializer(cached).data | {"cached": True}, status=status.HTTP_200_OK)

        self.check_ai_quota(request)
        try:
            snapshot, output, model_name, tokens = services.generate_cause_report(wafer)
        except services.LLMError as e:
            return Response({"detail": f"AI 응답을 받지 못했습니다. ({e})"}, status=status.HTTP_502_BAD_GATEWAY)
        report = AIReport.objects.create(wafer=wafer, requested_by=request.user, prompt_version=PROMPT_VERSION,
                                         input_snapshot=snapshot, output=output, model_name=model_name,
                                         total_tokens=tokens)
        return Response(AIReportSerializer(report).data | {"cached": False}, status=status.HTTP_201_CREATED)


class ReportDraftView(AIThrottleMixin, APIView):
    """POST /ai/report-drafts/
    {"mode": "draft", "memo": "..."} → 8D 섹션 초안
    {"mode": "proofread", "sections": {"symptom": "...", ...}} → 문장 교정 + 바꾼 이유
    """

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        req = DraftRequestSerializer(data=request.data)
        req.is_valid(raise_exception=True)
        self.check_ai_quota(request)
        d = req.validated_data
        try:
            output, model_name, tokens = services.draft_report(d["mode"], d["memo"], d["sections"])
        except services.LLMError as e:
            return Response({"detail": f"AI 응답을 받지 못했습니다. ({e})"}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"mode": d["mode"], "model_name": model_name, "is_mock": model_name == "mock",
                         "notice": services.MOCK_NOTE if model_name == "mock" else "AI 제안입니다. 내용을 확인한 뒤 사용하세요.",
                         "total_tokens": tokens, **output})
