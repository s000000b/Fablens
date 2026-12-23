from django.contrib.auth.models import AbstractUser
from django.db import models


def choices(*values):
    return [(value, value) for value in values]


class User(AbstractUser):
    """FabLens 사용자 (docs/erd.dbml — accounts_user)."""

    nickname = models.CharField(max_length=30, blank=True)
    bio = models.TextField(blank=True)
    avatar_image = models.TextField(blank=True)  # Normalized profile thumbnail only.
    avatar = models.CharField(max_length=16, default="Center", choices=choices("Center", "Donut", "Edge-Ring", "Scratch"))
    affiliation_type = models.CharField(max_length=30, blank=True, choices=choices(
        "대학교 / 대학원", "기업", "연구기관", "교육기관", "개인 / 취업 준비생", "기타"))
    affiliation = models.CharField(max_length=80, blank=True)
    role = models.CharField(max_length=30, blank=True, choices=choices(
        "공정 엔지니어", "수율 엔지니어", "품질 엔지니어", "장비 엔지니어", "반도체 설계 엔지니어",
        "데이터 분석가", "연구원", "학생", "취업 준비생", "기타"))
    experience = models.CharField(max_length=20, blank=True, choices=choices(
        "입문자", "1년 미만", "1~3년 미만", "3~5년 미만", "5~10년 미만", "10년 이상"))
    interest_patterns = models.JSONField(default=list, blank=True)
    show_affiliation = models.BooleanField(default=False)
    show_experience = models.BooleanField(default=False)
    show_interests = models.BooleanField(default=False)
    interest_steps = models.ManyToManyField("fab.ProcessStep", blank=True)
    followings = models.ManyToManyField(
        "self", symmetrical=False, related_name="followers", blank=True
    )

    def __str__(self):
        return self.nickname or self.username
