from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import User
from fab.models import FailureType, Lot, ProcessStep, Wafer

from .models import CaseReport
from .serializers import CaseReportSerializer


class CommunityApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username="author")
        cls.reader = User.objects.create_user(username="reader")
        cls.third = User.objects.create_user(username="third")
        cls.step = ProcessStep.objects.create(code="ETCH", name="식각")
        lot = Lot.objects.create(lot_name="test-lot")
        cls.wafer = Wafer.objects.create(
            lot=lot, wafer_index=1, die_size=1, map_data=[[2]], height=1, width=1,
            failure_type=FailureType.LOC, split=Wafer.Split.TRAINING, yield_rate=0,
            defect_count=1,
        )
        cls.payload = {
            "title": "국소 불량 사례",
            "wafer": cls.wafer.pk,
            "process_step": cls.step.pk,
            "failure_type": FailureType.LOC,
            "symptom": "국소 불량 관찰",
            "analysis": "외곽 분포 확인",
            "root_cause": "원인 미검증",
            "action": "추가 검사 계획",
            "result": "미검증",
        }
        cls.report = CaseReport.objects.create(
            author=cls.author, wafer=cls.wafer, process_step=cls.step,
            **{key: value for key, value in cls.payload.items() if key not in ("wafer", "process_step")},
        )

    def test_list_is_public_paginated_and_filters_cases(self):
        url = reverse("report-list")
        result = self.client.get(url, {"search": "외곽", "failure_type": "Loc", "step": self.step.pk})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["count"], 1)
        self.assertNotIn("analysis", result.data["results"][0])
        self.assertEqual(self.client.get(url, {"search": "no-match"}).data["results"], [])
        self.assertEqual(self.client.get(url, {"failure_type": "none"}).data["results"], [])
        self.assertEqual(self.client.get(url, {"step": self.step.pk + 1}).data["results"], [])
        self.assertEqual(self.client.post(url, self.payload, format="json").status_code, 401)

    def test_case_create_update_and_delete_require_owner(self):
        self.client.force_authenticate(self.author)
        created = self.client.post(reverse("report-list"), {**self.payload, "author": self.reader.pk}, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["author"]["id"], self.author.pk)
        self.assertEqual(created.data["like_count"], 0)
        url = reverse("report-detail", args=[created.data["id"]])
        updated = self.client.put(url, {**self.payload, "title": "수정"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.patch(url, {"title": "권한 없음"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.force_authenticate(self.author)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_linked_wafer_pattern_is_validated_against_stored_values(self):
        self.client.force_authenticate(self.author)
        url = reverse("report-detail", args=[self.report.pk])
        invalid = self.client.patch(url, {"failure_type": "none"}, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("failure_type", invalid.data)
        invalid_create = self.client.post(
            reverse("report-list"), {**self.payload, "failure_type": "none"}, format="json"
        )
        self.assertEqual(invalid_create.status_code, 400)
        detached = self.client.patch(url, {"wafer": None, "failure_type": None}, format="json")
        self.assertEqual(detached.status_code, 200)
        self.assertIsNone(detached.data["wafer"])
        self.assertEqual(
            self.client.patch(url, {"wafer": self.wafer.pk}, format="json").status_code, 400
        )

    def test_report_form_accepts_incomplete_sections_but_requires_some_content(self):
        self.client.force_authenticate(self.author)
        payload = {
            **self.payload, "analysis": "", "root_cause": "", "action": "", "result": "",
        }
        created = self.client.post(reverse("report-list"), payload, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["analysis"], "")
        url = reverse("report-detail", args=[created.data["id"]])
        self.assertEqual(self.client.patch(url, {"analysis": "추가 분석"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"symptom": "", "analysis": ""}, format="json").status_code, 400)
        self.assertEqual(
            self.client.post(reverse("report-list"), {**payload, "symptom": " "}, format="json").status_code,
            400,
        )

    def test_comment_is_scoped_to_case_and_author(self):
        url = reverse("report-comment-list", args=[self.report.pk])
        self.assertEqual(self.client.get(url).data["results"], [])
        self.assertEqual(self.client.post(url, {"content": "댓글"}, format="json").status_code, 401)
        self.client.force_authenticate(self.reader)
        created = self.client.post(url, {"content": "댓글"}, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.client.get(url).data["count"], 1)
        comment_id = created.data["id"]
        detail = reverse("report-comment-detail", args=[self.report.pk, comment_id])
        wrong_parent = reverse("report-comment-detail", args=[self.report.pk + 1, comment_id])
        self.assertEqual(self.client.patch(wrong_parent, {"content": "수정"}, format="json").status_code, 404)
        self.assertEqual(self.client.patch(detail, {"content": "수정"}, format="json").status_code, 200)
        self.client.force_authenticate(self.author)
        self.assertEqual(self.client.delete(detail).status_code, 403)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.delete(detail).status_code, 204)

    def test_reactions_are_idempotent_and_flags_belong_to_requesting_user(self):
        detail = reverse("report-detail", args=[self.report.pk])
        like = reverse("report-like", args=[self.report.pk])
        bookmark = reverse("report-bookmark", args=[self.report.pk])
        self.assertEqual(self.client.post(like).status_code, 401)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.post(like).status_code, 201)
        self.assertEqual(self.client.post(like).data, {"is_liked": True, "like_count": 1})
        self.assertEqual(self.client.post(bookmark).data, {"is_bookmarked": True, "bookmark_count": 1})
        self.assertEqual(self.client.post(bookmark).data["bookmark_count"], 1)
        self.client.force_authenticate(self.third)
        self.client.post(like)
        self.client.post(bookmark)
        self.client.force_authenticate(self.author)
        response = self.client.get(detail).data
        self.assertEqual((response["like_count"], response["bookmark_count"]), (2, 2))
        self.assertFalse(response["is_liked"])
        self.assertFalse(response["is_bookmarked"])
        self.assertEqual(response["view_count"], 1)
        self.client.force_authenticate(self.reader)
        response = self.client.get(detail).data
        self.assertTrue(response["is_liked"])
        self.assertTrue(response["is_bookmarked"])
        self.assertEqual(response["view_count"], 2)
        for url in (like, bookmark):
            self.assertEqual(self.client.delete(url).status_code, 204)
            self.assertEqual(self.client.delete(url).status_code, 204)
        self.report.refresh_from_db()
        self.assertEqual(self.report.like_users.count(), 1)
        self.assertEqual(self.report.bookmark_users.count(), 1)

    def test_deleting_optional_links_preserves_case(self):
        self.wafer.delete()
        self.step.delete()
        response = self.client.get(reverse("report-detail", args=[self.report.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["wafer"])
        self.assertIsNone(response.data["process_step"])

    def test_edit_preserves_view_count_increment_after_report_was_loaded(self):
        loaded = CaseReport.objects.get(pk=self.report.pk)
        CaseReport.objects.filter(pk=loaded.pk).update(view_count=2)
        serializer = CaseReportSerializer(loaded, data={"title": "수정"}, partial=True)
        serializer.is_valid(raise_exception=True)
        self.assertEqual(serializer.save().view_count, 2)
