"""WBS 4.3 N+1 쿼리 점검.

    python manage.py test config.tests_queries

데이터가 늘어나도 API 한 번에 실행되는 SQL 수가 늘지 않아야 한다.
데이터를 적게 넣고 한 번, 많이 넣고 한 번 쿼리 수를 세어 비교한다.
"""
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from accounts.models import User
from community.models import CaseReport, Comment
from fab.models import Lot

from ._testdata import base_data, make_report, make_wafer

API = "/api/v1"


class NoNPlusOne(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.d = base_data()
        # 좋아요 이력이 비어 있으면 Django 가 일부 쿼리를 아예 생략해서 비교가 불공평해진다
        cls.d["report"].like_users.add(cls.d["other"])

    def count(self, url, user=None):
        self.client.force_authenticate(user)
        with CaptureQueriesContext(connection) as ctx:
            res = self.client.get(API + url)
        self.assertEqual(res.status_code, 200, url)
        return len(ctx.captured_queries)

    def grow(self):
        """사례·댓글·웨이퍼·작성자를 늘린다."""
        d = self.d
        lot = d["lot"]
        for i in range(3, 13):
            make_wafer(lot, i)
        Lot.objects.create(lot_name="lotB", wafer_count=0, avg_yield=0.5)
        for i in range(8):
            u = User.objects.create_user(f"u{i}", password="x")
            r = make_report(u, d["w1"], d["step"], title=f"사례 {i}")
            r.like_users.add(d["author"], d["other"])
            Comment.objects.create(report=d["report"], author=u, content=f"댓글 {i}")

    def test_query_count_does_not_grow(self):
        d = self.d
        urls = [
            ("/reports/", None),
            ("/reports/?search=링", None),
            (f"/reports/{d['report'].id}/comments/", None),
            (f"/reports/{d['report'].id}/", d["other"]),
            (f"/reports/{d['report'].id}/related/", None),
            ("/recommendations/reports/", None),
            ("/recommendations/reports/", d["other"]),
            ("/wafers/", None),
            ("/wafers/?with_map=true", None),
            (f"/wafers/{d['w1'].id}/similar/", d["other"]),
            ("/lots/", None),
            (f"/lots/{d['lot'].id}/", None),
            ("/dashboard/summary/", None),
        ]
        before = [self.count(url, user) for url, user in urls]
        self.grow()
        report = []
        for (url, user), first in zip(urls, before):
            after = self.count(url, user)
            who = "로그인" if user else "비로그인"
            report.append(f"{url:45s} {who:5s} {first:>3} → {after:>3}")
            with self.subTest(url=url, user=who):
                self.assertLessEqual(after, first, f"{url}: {first} → {after} (N+1 의심)")
        print("\n[4.3 쿼리 수: 데이터 적을 때 → 많을 때]\n" + "\n".join(report))
