from rest_framework import serializers

from .models import AIReport
from .services import MOCK_NOTE, SECTIONS


class AIReportSerializer(serializers.ModelSerializer):
    is_mock = serializers.SerializerMethodField()
    notice = serializers.SerializerMethodField()

    class Meta:
        model = AIReport
        fields = ["id", "wafer", "prompt_version", "model_name", "is_mock", "notice",
                  "total_tokens", "created_at", "input_snapshot", "output"]

    def get_is_mock(self, obj):
        return obj.model_name == "mock"

    def get_notice(self, obj):
        if obj.model_name == "mock":
            return MOCK_NOTE
        return "AI 원인 가설입니다. 확신도는 추가 점검의 우선순위이며 실제 원인은 공정 이력으로 확인해야 합니다."


class CauseRequestSerializer(serializers.Serializer):
    regenerate = serializers.BooleanField(default=False)


class DraftRequestSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=["draft", "proofread"])
    memo = serializers.CharField(required=False, allow_blank=True, max_length=3000, default="")
    sections = serializers.DictField(child=serializers.CharField(allow_blank=True, max_length=3000),
                                     required=False, default=dict)

    def validate(self, attrs):
        if attrs["mode"] == "draft" and not attrs["memo"].strip():
            raise serializers.ValidationError({"memo": "draft 모드에는 메모가 필요합니다."})
        if attrs["mode"] == "proofread":
            unknown = set(attrs["sections"]) - set(SECTIONS)
            if unknown:
                raise serializers.ValidationError({"sections": f"알 수 없는 섹션: {sorted(unknown)}"})
            if not any(v.strip() for v in attrs["sections"].values()):
                raise serializers.ValidationError({"sections": "proofread 모드에는 내용이 있는 섹션이 필요합니다."})
        return attrs
