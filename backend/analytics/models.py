from django.db import models


class SecomSample(models.Model):
    """UCI SECOM 측정 샘플 1건 (WM-811K 웨이퍼·로트와 연결하지 않는 독립 데이터)."""

    sample_no = models.PositiveIntegerField(unique=True)  # 원본 행 순서 1~1,567
    measured_at = models.DateTimeField()
    is_fail = models.BooleanField()  # 라벨 1 = Fail, -1 = Pass
    features = models.JSONField()  # 590개 측정값, 결측은 null

    class Meta:
        ordering = ["measured_at", "sample_no"]

    def __str__(self):
        return f"SECOM #{self.sample_no} ({'Fail' if self.is_fail else 'Pass'})"


class ProcessVariable(models.Model):
    """SECOM 변수 0~589의 통계. 변수의 실제 의미는 익명화되어 있다."""

    index = models.PositiveSmallIntegerField(unique=True)
    missing_rate = models.FloatField()
    is_constant = models.BooleanField(default=False)  # 분산 0 (값이 하나뿐)
    mean = models.FloatField(null=True, blank=True)  # Pass 샘플 기준
    std = models.FloatField(null=True, blank=True)
    ucl = models.FloatField(null=True, blank=True)  # mean + 3σ
    lcl = models.FloatField(null=True, blank=True)  # mean - 3σ
    importance = models.FloatField(default=0)  # Pass/Fail 평균 차이 |t| (Welch)
    is_selected = models.BooleanField(default=False)  # 핵심 변수 상위 20

    class Meta:
        ordering = ["index"]

    def __str__(self):
        return f"변수 {self.index}"
