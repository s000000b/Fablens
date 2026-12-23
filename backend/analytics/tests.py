import datetime as dt

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import ProcessVariable, SecomSample

API = "/api/v1/secom"


class AnalyticsApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        t0 = timezone.make_aware(dt.datetime(2008, 7, 19, 11, 55))
        # 변수 0: 쓸 수 있는 변수 (평균 10, σ 1 → UCL 13, LCL 7), 변수 1: 분산 0
        values = [10, 11, 9, None, 20]  # 마지막 값은 UCL 초과
        for i, v in enumerate(values):
            SecomSample.objects.create(sample_no=i + 1, measured_at=t0 + dt.timedelta(hours=i),
                                       is_fail=(i == 4), features=[v, 5.0])
        ProcessVariable.objects.create(index=0, missing_rate=0.2, mean=10, std=1, ucl=13, lcl=7,
                                       importance=3.5, is_selected=True)
        ProcessVariable.objects.create(index=1, missing_rate=0, is_constant=True)
        cls.user = get_user_model().objects.create_user("tester", password="pw-12345!")

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.user)

    def test_login_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f"{API}/summary/").status_code, 401)
        self.assertEqual(self.client.get(f"{API}/variables/").status_code, 401)

    def test_summary(self):
        r = self.client.get(f"{API}/summary/")
        self.assertEqual(r.data["sample_count"], 5)
        self.assertEqual(r.data["fail_count"], 1)
        self.assertEqual(r.data["usable_variable_count"], 1)
        self.assertEqual(r.data["constant_variable_count"], 1)

    def test_variable_filters(self):
        self.assertEqual(self.client.get(f"{API}/variables/").data["count"], 2)
        r = self.client.get(f"{API}/variables/", {"selected": "true"})
        self.assertEqual([v["index"] for v in r.data["results"]], [0])
        r = self.client.get(f"{API}/variables/", {"usable": "true"})
        self.assertEqual(r.data["count"], 1)

    def test_spc(self):
        r = self.client.get(f"{API}/variables/0/spc/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["usable"])
        self.assertEqual(len(r.data["points"]), 5)
        self.assertIsNone(r.data["points"][3]["value"])  # 결측
        self.assertTrue(r.data["points"][4]["out_of_control"])
        self.assertEqual(r.data["out_of_control_count"], 1)
        self.assertEqual(r.data["out_of_control_fail_count"], 1)
        self.assertEqual(r.data["fail_mean"], 20)

    def test_spc_unusable_variable(self):
        r = self.client.get(f"{API}/variables/1/spc/")
        self.assertFalse(r.data["usable"])
        self.assertEqual(r.data["out_of_control_count"], 0)

    def test_variable_not_found(self):
        self.assertEqual(self.client.get(f"{API}/variables/999/spc/").status_code, 404)
