from django.contrib.auth import get_user_model
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.core.cache import cache
from rest_framework.test import APITestCase

from .models import Lot, ProcessStep, Wafer

API = "/api/v1"


def make_wafer(lot, idx, ftype, y):
    return Wafer.objects.create(
        lot=lot, wafer_index=idx, die_size=4, map_data=[[0, 1], [2, 1]], height=2, width=2,
        failure_type=ftype, split="Training", yield_rate=y, defect_count=1,
        feature_vector=[0.1] * 40 + [0.25],
    )


class FabApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        ProcessStep.objects.create(code="ETCH", name="식각")
        cls.lot_a = Lot.objects.create(lot_name="lotA", wafer_count=2, avg_yield=0.6)
        cls.lot_b = Lot.objects.create(lot_name="lotB", wafer_count=1, avg_yield=0.95)
        cls.w1 = make_wafer(cls.lot_a, 1, "Edge-Ring", 0.5)
        cls.w2 = make_wafer(cls.lot_a, 2, "none", 0.7)
        cls.w3 = make_wafer(cls.lot_b, 1, "none", 0.95)
        cls.user = get_user_model().objects.create_user("tester", password="pw-12345!")

    def setUp(self):
        cache.clear()

    def test_process_steps_public(self):
        r = self.client.get(f"{API}/process-steps/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data[0]["name"], "식각")

    def test_wafer_list_filter_and_no_map(self):
        r = self.client.get(f"{API}/wafers/", {"failure_type": "none", "yield_min": 0.8})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 1)
        self.assertNotIn("map_data", r.data["results"][0])

    def test_wafer_list_with_map(self):
        r = self.client.get(f"{API}/wafers/", {"lot": self.lot_a.id, "with_map": "true"})
        self.assertEqual(r.data["count"], 2)
        self.assertIn("map_data", r.data["results"][0])

    def test_wafer_list_query_count(self):
        with CaptureQueriesContext(connection) as ctx:
            self.client.get(f"{API}/wafers/")
        self.assertLessEqual(len(ctx), 2)  # count + 목록 1번 (N+1 없음)

    def test_wafer_detail_zone_density(self):
        r = self.client.get(f"{API}/wafers/{self.w1.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["zone_density"]), 5)
        self.assertEqual(len(r.data["zone_density"][0]), 8)
        self.assertEqual(r.data["overall_defect_rate"], 0.25)
        self.assertFalse(r.data["is_bookmarked"])

    def test_bookmark_requires_login(self):
        r = self.client.post(f"{API}/wafers/{self.w1.id}/bookmark/")
        self.assertEqual(r.status_code, 401)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(f"{API}/wafers/{self.w1.id}/bookmark/").status_code, 201)
        self.assertTrue(self.client.get(f"{API}/wafers/{self.w1.id}/").data["is_bookmarked"])
        self.assertEqual(self.client.delete(f"{API}/wafers/{self.w1.id}/bookmark/").status_code, 204)

    def test_lot_list_ordering_and_detail(self):
        r = self.client.get(f"{API}/lots/", {"ordering": "avg_yield"})
        self.assertEqual(r.data["results"][0]["lot_name"], "lotA")
        d = self.client.get(f"{API}/lots/{self.lot_a.id}/")
        self.assertEqual(d.data["pattern_counts"], {"Edge-Ring": 1, "none": 1})
        self.assertEqual(len(d.data["wafers"]), 2)

    def test_dashboard_summary(self):
        r = self.client.get(f"{API}/dashboard/summary/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["wafer_count"], 3)
        self.assertEqual(r.data["defect_wafer_count"], 1)
        self.assertEqual(sum(b["count"] for b in r.data["yield_histogram"]), 3)
        self.assertEqual(r.data["worst_lots"][0]["lot_name"], "lotA")

    def test_similar_requires_login_and_ranks(self):
        # w2 와 같은 분포의 웨이퍼, 전혀 다른 분포의 웨이퍼를 추가
        near = make_wafer(self.lot_b, 2, "none", 0.7)
        far = make_wafer(self.lot_b, 3, "Center", 0.4)
        far.feature_vector = [1.0] + [0.0] * 40
        far.save()
        url = f"{API}/wafers/{self.w2.id}/similar/"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_authenticate(self.user)
        r = self.client.get(url, {"k": 4})
        self.assertEqual(r.status_code, 200)
        ids = [x["id"] for x in r.data["results"]]
        self.assertEqual(len(ids), 4)
        self.assertNotIn(self.w2.id, ids)          # 자기 자신 제외
        self.assertEqual(ids[-1], far.id)           # 가장 다른 웨이퍼가 꼴찌
        self.assertAlmostEqual(r.data["results"][0]["similarity"], 1.0, places=3)
        self.assertIn("map_data", r.data["results"][0])
        self.assertEqual(self.client.get(url, {"k": "abc"}).status_code, 400)

    def test_not_found(self):
        self.assertEqual(self.client.get(f"{API}/wafers/99999/").status_code, 404)
