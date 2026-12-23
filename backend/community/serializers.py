from rest_framework import serializers

from accounts.models import User

from .models import CaseReport, Comment


REPORT_SECTIONS = ("symptom", "analysis", "root_cause", "action", "result")


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "nickname")


class CaseReportSummarySerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    like_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = CaseReport
        fields = ("id", "title", "author", "failure_type", "process_step", "like_count", "created_at")


class CaseReportSerializer(CaseReportSummarySerializer):
    bookmark_count = serializers.IntegerField(read_only=True, default=0)
    is_liked = serializers.BooleanField(read_only=True, default=False)
    is_bookmarked = serializers.BooleanField(read_only=True, default=False)

    class Meta(CaseReportSummarySerializer.Meta):
        fields = (
            *CaseReportSummarySerializer.Meta.fields,
            "wafer", "symptom", "analysis", "root_cause", "action", "result",
            "view_count", "bookmark_count", "is_liked", "is_bookmarked", "updated_at",
        )
        read_only_fields = ("view_count",)
        extra_kwargs = {
            "failure_type": {"allow_blank": False},
            **{field: {"allow_blank": True, "required": False} for field in REPORT_SECTIONS},
        }

    def validate(self, attrs):
        existing = self.instance
        wafer = attrs.get("wafer", getattr(existing, "wafer", None))
        pattern = attrs.get("failure_type", getattr(existing, "failure_type", None))
        if wafer is not None and wafer.failure_type != pattern:
            raise serializers.ValidationError(
                {"failure_type": "연결한 웨이퍼의 패턴과 일치해야 합니다."}
            )
        if existing is None or any(field in attrs for field in REPORT_SECTIONS):
            if not any(
                attrs.get(field, getattr(existing, field, "")).strip()
                for field in REPORT_SECTIONS
            ):
                raise serializers.ValidationError("본문 섹션을 하나 이상 작성해 주세요.")
        return attrs

    def update(self, instance, validated_data):
        if "wafer" in validated_data or "failure_type" in validated_data:
            validated_data.setdefault("wafer", instance.wafer)
            validated_data.setdefault("failure_type", instance.failure_type)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save(update_fields=[*validated_data, "updated_at"])
        instance.refresh_from_db(fields=["view_count"])
        return instance


class CommentSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "author", "content", "created_at")
