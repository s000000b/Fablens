from django.conf import settings
from django.db import models

from fab.models import FailureType


class CaseReport(models.Model):
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="case_reports"
    )
    wafer = models.ForeignKey("fab.Wafer", on_delete=models.SET_NULL, null=True, blank=True)
    process_step = models.ForeignKey(
        "fab.ProcessStep", on_delete=models.SET_NULL, null=True, blank=True
    )
    failure_type = models.CharField(
        max_length=10, choices=FailureType.choices, null=True, blank=True
    )
    title = models.CharField(max_length=100)
    symptom = models.TextField()
    analysis = models.TextField()
    root_cause = models.TextField()
    action = models.TextField()
    result = models.TextField()
    view_count = models.PositiveIntegerField(default=0)
    like_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="liked_reports", blank=True
    )
    bookmark_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="bookmarked_reports", blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title


class Comment(models.Model):
    report = models.ForeignKey(CaseReport, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="case_comments"
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
