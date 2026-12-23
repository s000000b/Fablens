from django.core.cache import cache
from django.db.models import Max, Min
from rest_framework import permissions, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.filters import OrderingFilter
from rest_framework.response import Response

from .models import ProcessVariable, SecomSample
from .serializers import ProcessVariableSerializer

SPC_CACHE_SECONDS = 60 * 60


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def secom_summary(request):
    """GET /secom/summary/ — 샘플 수, Fail 비율, 측정 기간, 변수 현황 (FR-12)."""
    total = SecomSample.objects.count()
    fail = SecomSample.objects.filter(is_fail=True).count()
    period = SecomSample.objects.aggregate(start=Min("measured_at"), end=Max("measured_at"))
    return Response({
        "sample_count": total,
        "fail_count": fail,
        "fail_rate": round(fail / total, 4) if total else 0,
        "period": period,
        "variable_count": ProcessVariable.objects.count(),
        "usable_variable_count": ProcessVariable.objects.filter(ucl__isnull=False).count(),
        "constant_variable_count": ProcessVariable.objects.filter(is_constant=True).count(),
        "selected_variable_count": ProcessVariable.objects.filter(is_selected=True).count(),
        "note": "변수의 실제 의미(장비·센서)는 익명화되어 있습니다.",
    })


class ProcessVariableViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /secom/variables/?selected=true&usable=true&ordering=-importance
    GET /secom/variables/{index}/ · GET /secom/variables/{index}/spc/   (로그인 필요)
    """

    queryset = ProcessVariable.objects.all()
    serializer_class = ProcessVariableSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "index"
    filter_backends = [OrderingFilter]
    ordering_fields = ["index", "importance", "missing_rate"]
    ordering = ["-importance", "index"]

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if p.get("selected") in ("true", "1"):
            qs = qs.filter(is_selected=True)
        if p.get("usable") in ("true", "1"):
            qs = qs.filter(ucl__isnull=False)
        return qs

    @action(detail=True, methods=["get"])
    def spc(self, request, index=None):
        """관리도 데이터 (FR-13): 시간순 측정값, 평균, UCL/LCL, 관리 한계 이탈 표시.

        결측값은 value 를 null 로 둔다 (선이 끊기게 그리면 됨).
        관리도를 그릴 수 없는 변수(결측 50% 초과·분산 0)는 usable=false 로 응답한다.
        """
        var = self.get_object()
        key = f"spc:{var.index}"
        data = cache.get(key)
        if data is None:
            data = self._build_spc(var)
            cache.set(key, data, SPC_CACHE_SECONDS)
        return Response(data)

    @staticmethod
    def _build_spc(var):
        usable = var.ucl is not None
        points, out_count, out_fail = [], 0, 0
        fail_vals, pass_vals = [], []
        rows = SecomSample.objects.order_by("measured_at", "sample_no").values_list(
            "sample_no", "measured_at", "is_fail", "features")
        for sample_no, measured_at, is_fail, features in rows:
            v = features[var.index] if var.index < len(features) else None
            out = usable and v is not None and (v > var.ucl or v < var.lcl)
            if v is not None:
                (fail_vals if is_fail else pass_vals).append(v)
            if out:
                out_count += 1
                out_fail += int(is_fail)
            points.append({"sample_no": sample_no, "measured_at": measured_at,
                           "value": v, "is_fail": is_fail, "out_of_control": bool(out)})
        mean = lambda xs: round(sum(xs) / len(xs), 6) if xs else None  # noqa: E731
        return {
            "index": var.index,
            "usable": usable,
            "mean": var.mean, "ucl": var.ucl, "lcl": var.lcl,
            "importance": var.importance,
            "out_of_control_count": out_count,
            "out_of_control_fail_count": out_fail,
            "pass_mean": mean(pass_vals),
            "fail_mean": mean(fail_vals),
            "points": points,
        }
