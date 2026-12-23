from django.conf import settings
from django.db import models


class AIReport(models.Model):
    """AI 원인 가설 리포트 캐시 (FR-18). 같은 웨이퍼·같은 프롬프트 버전이면 재사용한다."""

    wafer = models.ForeignKey("fab.Wafer", on_delete=models.CASCADE, related_name="ai_reports")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="ai_reports")
    prompt_version = models.CharField(max_length=10)
    input_snapshot = models.JSONField()  # 모델에 넘긴 근거 데이터 (화면의 '근거' 표시용)
    output = models.JSONField()  # 스키마 검증을 통과한 결과만 저장
    model_name = models.CharField(max_length=50)  # 'mock' 이면 모의 응답
    total_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["wafer", "prompt_version", "-created_at"], name="idx_aireport_cache"),
        ]

    def __str__(self):
        return f"AIReport wafer={self.wafer_id} {self.prompt_version} ({self.model_name})"
