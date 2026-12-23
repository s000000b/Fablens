from rest_framework import serializers

from .models import Lot, ProcessStep, Wafer

N_RINGS, N_SECTORS = 5, 8


class ProcessStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcessStep
        fields = ["id", "code", "name", "description"]


class WaferListSerializer(serializers.ModelSerializer):
    """목록용: 맵(map_data)은 기본 제외 (NFR-05). ?with_map=true 일 때만 포함."""

    lot_name = serializers.CharField(source="lot.lot_name", read_only=True)

    class Meta:
        model = Wafer
        fields = ["id", "lot", "lot_name", "wafer_index", "failure_type", "yield_rate",
                  "defect_count", "die_size", "height", "width", "split"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context.get("with_map"):
            data["map_data"] = instance.map_data
        return data


class WaferDetailSerializer(serializers.ModelSerializer):
    lot_name = serializers.CharField(source="lot.lot_name", read_only=True)
    zone_density = serializers.SerializerMethodField()
    overall_defect_rate = serializers.SerializerMethodField()
    is_bookmarked = serializers.SerializerMethodField()

    class Meta:
        model = Wafer
        fields = ["id", "lot", "lot_name", "wafer_index", "failure_type", "yield_rate",
                  "defect_count", "die_size", "height", "width", "split", "map_data",
                  "zone_density", "overall_defect_rate", "is_bookmarked"]

    def get_zone_density(self, obj):
        """특징 벡터 앞 40개 → [링 5개][섹터 8개] 불량 밀도 (화면의 구역 밀도 토글용)."""
        v = obj.feature_vector or []
        if len(v) < N_RINGS * N_SECTORS:
            return []
        return [v[r * N_SECTORS:(r + 1) * N_SECTORS] for r in range(N_RINGS)]

    def get_overall_defect_rate(self, obj):
        v = obj.feature_vector or []
        return v[-1] if len(v) == N_RINGS * N_SECTORS + 1 else None

    def get_is_bookmarked(self, obj):
        user = self.context["request"].user
        return user.is_authenticated and obj.bookmarked_by.filter(pk=user.pk).exists()


class LotListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lot
        fields = ["id", "lot_name", "wafer_count", "avg_yield"]


class LotDetailSerializer(serializers.ModelSerializer):
    wafers = serializers.SerializerMethodField()
    pattern_counts = serializers.SerializerMethodField()

    class Meta:
        model = Lot
        fields = ["id", "lot_name", "wafer_count", "avg_yield", "pattern_counts", "wafers"]

    def get_wafers(self, obj):
        qs = obj.wafers.select_related("lot").order_by("wafer_index")
        return WaferListSerializer(qs, many=True, context={"with_map": True}).data

    def get_pattern_counts(self, obj):
        counts = {}
        for t in obj.wafers.values_list("failure_type", flat=True):
            counts[t] = counts.get(t, 0) + 1
        return counts
