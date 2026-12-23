from django.db.models import Avg, Count
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from .filters import WaferFilter
from .models import Lot, ProcessStep, Wafer
from .recommend import similar_wafers
from .serializers import (LotDetailSerializer, LotListSerializer, ProcessStepSerializer,
                          WaferDetailSerializer, WaferListSerializer)


class ProcessStepViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /process-steps/ — 공정 단계 목록 (공개, 페이지 없음)."""

    queryset = ProcessStep.objects.all()
    serializer_class = ProcessStepSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class LotViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /lots/?ordering=avg_yield&search=lot12 · GET /lots/{id}/ (공개)."""

    queryset = Lot.objects.all()
    permission_classes = [permissions.AllowAny]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["lot_name"]
    ordering_fields = ["avg_yield", "wafer_count", "lot_name"]

    def get_serializer_class(self):
        return LotDetailSerializer if self.action == "retrieve" else LotListSerializer


class WaferViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /wafers/?failure_type=Edge-Ring&yield_min=0.5&lot=3&ordering=yield_rate&with_map=true
    GET /wafers/{id}/ · POST·DELETE /wafers/{id}/bookmark/ · GET /wafers/{id}/similar/?k=6
    """

    queryset = Wafer.objects.select_related("lot")
    permission_classes = [permissions.AllowAny]
    filterset_class = WaferFilter
    ordering_fields = ["yield_rate", "defect_count", "id", "wafer_index"]
    ordering = ["id"]

    def get_serializer_class(self):
        return WaferDetailSerializer if self.action == "retrieve" else WaferListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["with_map"] = self.request.query_params.get("with_map") in ("true", "1")
        return ctx

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list" and not self.request.query_params.get("with_map") in ("true", "1"):
            qs = qs.defer("map_data", "feature_vector")  # 목록에서는 큰 JSON을 읽지 않음
        return qs

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def similar(self, request, pk=None):
        """유사 웨이퍼 추천 Top-k (FR-09, 로그인 필요). k 는 1~20, 기본 6."""
        wafer = self.get_object()
        try:
            k = min(max(int(request.query_params.get("k", 6)), 1), 20)
        except ValueError:
            return Response({"detail": "k 는 1~20 사이 정수여야 합니다."}, status=status.HTTP_400_BAD_REQUEST)
        pairs = similar_wafers(wafer.id, k)
        objs = Wafer.objects.select_related("lot").in_bulk([i for i, _ in pairs])
        results = []
        for wid, sim in pairs:
            item = WaferListSerializer(objs[wid], context={"with_map": True}).data
            item["similarity"] = sim
            results.append(item)
        return Response({
            "base": {"id": wafer.id, "failure_type": wafer.failure_type},
            "method": "cosine similarity of 41-dim zone defect density",
            "results": results,
        })

    @action(detail=True, methods=["post", "delete"], permission_classes=[permissions.IsAuthenticated])
    def bookmark(self, request, pk=None):
        wafer = self.get_object()
        if request.method == "POST":
            wafer.bookmarked_by.add(request.user)
            return Response({"is_bookmarked": True}, status=status.HTTP_201_CREATED)
        wafer.bookmarked_by.remove(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def dashboard_summary(request):
    """GET /dashboard/summary/ — 대시보드 KPI·패턴 분포·수율 분포·수율 하위 로트 (FR-04).

    수율은 0~1 로 응답한다. 화면에서 % 로 바꿔 표시한다 (팀 합의).
    """
    wafers = Wafer.objects.all()
    total = wafers.aggregate(n=Count("id"), avg=Avg("yield_rate"))

    patterns = list(
        wafers.values("failure_type")
        .annotate(count=Count("id"), avg_yield=Avg("yield_rate"))
        .order_by("-count")
    )
    for p in patterns:
        p["avg_yield"] = round(p["avg_yield"], 4)

    bins = [0] * 10  # 0.0~0.1, …, 0.9~1.0
    for y in wafers.values_list("yield_rate", flat=True):
        bins[min(int(y * 10), 9)] += 1
    histogram = [{"range": [round(i / 10, 1), round((i + 1) / 10, 1)], "count": c} for i, c in enumerate(bins)]

    worst_lots = LotListSerializer(Lot.objects.order_by("avg_yield")[:10], many=True).data

    return Response({
        "wafer_count": total["n"],
        "lot_count": Lot.objects.count(),
        "avg_yield": round(total["avg"] or 0, 4),
        "defect_wafer_count": wafers.exclude(failure_type="none").count(),
        "patterns": patterns,
        "yield_histogram": histogram,
        "worst_lots": worst_lots,
    })
