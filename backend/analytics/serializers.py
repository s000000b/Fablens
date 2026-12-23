from rest_framework import serializers

from .models import ProcessVariable


class ProcessVariableSerializer(serializers.ModelSerializer):
    usable = serializers.SerializerMethodField()

    class Meta:
        model = ProcessVariable
        fields = ["index", "is_selected", "importance", "missing_rate", "is_constant",
                  "mean", "std", "ucl", "lcl", "usable"]

    def get_usable(self, obj):
        """관리도를 그릴 수 있는 변수인지 (결측 50% 이하 · 분산 > 0)."""
        return obj.ucl is not None
