from django.conf import settings
from django.db import models


class FailureType(models.TextChoices):
    """WM-811K 원본 라벨 표기를 그대로 사용 (docs/data-check.md — 'none'은 소문자)."""

    NONE = "none", "정상"
    CENTER = "Center", "Center"
    DONUT = "Donut", "Donut"
    EDGE_LOC = "Edge-Loc", "Edge-Loc"
    EDGE_RING = "Edge-Ring", "Edge-Ring"
    LOC = "Loc", "Loc"
    NEAR_FULL = "Near-full", "Near-full"
    RANDOM = "Random", "Random"
    SCRATCH = "Scratch", "Scratch"


class ProcessStep(models.Model):
    """공정 단계 마스터 (포토/식각/증착/CMP/이온주입/세정/기타)."""

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=30)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Lot(models.Model):
    lot_name = models.CharField(max_length=20, unique=True)  # 실측 최대 8자
    wafer_count = models.PositiveIntegerField(default=0)  # 적재된 웨이퍼 수
    avg_yield = models.FloatField(default=0)  # 0~1, 적재된 웨이퍼 기준

    class Meta:
        ordering = ["lot_name"]

    def __str__(self):
        return self.lot_name


class Wafer(models.Model):
    class Split(models.TextChoices):
        TRAINING = "Training", "Training"
        TEST = "Test", "Test"

    lot = models.ForeignKey(Lot, on_delete=models.CASCADE, related_name="wafers")
    wafer_index = models.PositiveSmallIntegerField()  # 실측 1~25
    die_size = models.PositiveIntegerField()
    map_data = models.JSONField()  # 2D: 0=빈 영역, 1=정상, 2=불량
    height = models.PositiveSmallIntegerField()
    width = models.PositiveSmallIntegerField()
    failure_type = models.CharField(max_length=10, choices=FailureType.choices)
    split = models.CharField(max_length=8, choices=Split.choices, blank=True)  # 원본 trianTestLabel
    yield_rate = models.FloatField()  # 0~1, 정상 ÷ (정상 + 불량)
    defect_count = models.PositiveIntegerField()
    feature_vector = models.JSONField(default=list)  # 41차원 (5링×8섹터 + 전체 불량률)
    bookmarked_by = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="bookmarked_wafers", blank=True
    )  # 선택 기능 FR-08

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["lot", "wafer_index"], name="uniq_wafer_lot_index"),
        ]
        indexes = [
            models.Index(fields=["failure_type"], name="idx_wafer_failure_type"),
            models.Index(fields=["yield_rate"], name="idx_wafer_yield"),
        ]

    def __str__(self):
        return f"{self.lot.lot_name}-{self.wafer_index} ({self.failure_type})"
