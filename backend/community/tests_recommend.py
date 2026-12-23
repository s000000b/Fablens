"""사례 추천 테스트 (WBS 2.8). 실행: python manage.py test community"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from fab.models import Lot, ProcessStep, Wafer

from .models import CaseReport

User = get_user_model()


class ReportRecommendationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.etch = ProcessStep.objects.create(code="ETCH", name="식각")
        cls.cmp = ProcessStep.objects.create(code="CMP", name="CMP")
        cls.me = User.objects.create_user("me", password="pw-12345!")
        cls.me.interest_steps.add(cls.etch)
        cls.other = User.objects.create_user("other", password="pw-12345!")
        fans = [User.objects.create_user(f"fan{i}", password="pw-12345!") for i in range(3)]

        def report(title, ftype, step, author=None):
            return CaseReport.objects.create(author=author or cls.other, title=title, failure_type=ftype,
                                             process_step=step, symptom="s", analysis="a",
                                             root_cause="r", action="a", result="r")

        cls.r_etch_ring = report("식각 링", "Edge-Ring", cls.etch)
        cls.r_cmp_center = report("CMP 센터", "Center", cls.cmp)
        cls.r_cmp_ring = report("CMP 링", "Edge-Ring", cls.cmp)
        cls.r_popular = report("인기 글", "Scratch", None)
        cls.r_mine = report("내 글", "Edge-Ring", cls.etch, author=cls.me)
        cls.r_liked = report("이미 좋아요", "Center", cls.cmp)
        cls.r_liked.like_users.add(cls.me)
        for f in fans:
            cls.r_popular.like_users.add(f)
        lot = Lot.objects.create(lot_name="lotA", wafer_count=1, avg_yield=0.8)
        cls.wafer = Wafer.objects.create(lot=lot, wafer_index=1, die_size=4, map_data=[[1]], height=1,
                                         width=1, failure_type="Edge-Ring", yield_rate=0.8, defect_count=0)

    def ids(self, r):
        return [x["id"] for x in r.data["results"]]

    def test_anonymous_popularity_first(self):
        r = self.client.get("/api/v1/recommendations/reports/")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["personalized"])
        self.assertEqual(self.ids(r)[0], self.r_popular.id)

    def test_personalized_uses_interest_and_history_and_excludes(self):
        self.client.force_authenticate(self.me)
        r = self.client.get("/api/v1/recommendations/reports/")
        ids = self.ids(r)
        self.assertTrue(r.data["personalized"])
        self.assertNotIn(self.r_mine.id, ids)    # 내 글 제외
        self.assertNotIn(self.r_liked.id, ids)   # 이미 좋아요한 글 제외
        self.assertEqual(ids[0], self.r_etch_ring.id)  # 관심 공정(식각) 0.4 가 가장 큼
        # 좋아요한 글이 Center → Center 글이 Edge-Ring CMP 글보다 앞
        self.assertLess(ids.index(self.r_cmp_center.id), ids.index(self.r_cmp_ring.id))
        self.assertIn("관심 공정(식각) 일치", r.data["results"][0]["reasons"])

    def test_wafer_context(self):
        r = self.client.get("/api/v1/recommendations/reports/", {"wafer": self.wafer.id, "limit": 2})
        self.assertEqual(r.data["context_failure_type"], "Edge-Ring")
        self.assertEqual(len(r.data["results"]), 2)
        self.assertTrue(all(x["failure_type"] == "Edge-Ring" for x in r.data["results"]))
        self.assertEqual(self.client.get("/api/v1/recommendations/reports/", {"wafer": 9999}).status_code, 404)

    def test_related_same_pattern_then_step(self):
        r = self.client.get(f"/api/v1/reports/{self.r_etch_ring.id}/related/")
        ids = self.ids(r)
        self.assertNotIn(self.r_etch_ring.id, ids)  # 자기 자신 제외
        self.assertEqual(ids[0], self.r_mine.id)     # 같은 패턴 + 같은 공정
        self.assertEqual(ids[1], self.r_cmp_ring.id)  # 같은 패턴
        self.assertNotIn(self.r_cmp_center.id, ids)  # 공통점 없음 → 제외

    def test_related_not_found(self):
        self.assertEqual(self.client.get("/api/v1/reports/9999/related/").status_code, 404)
