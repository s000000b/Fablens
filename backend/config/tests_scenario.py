"""WBS 4.2 시나리오 테스트 — 비로그인 / 로그인 / 작성자 권한.

    python manage.py test config.tests_scenario

- AI 를 실제로 호출하는 요청은 보내지 않는다 (401·400 처럼 호출 전에 끝나는 경우만 확인).
  .env 에 GMS 키가 있어도 테스트가 토큰을 쓰지 않는다.
"""
from rest_framework import status
from rest_framework.test import APITestCase

from community.models import CaseReport, Comment

from ._testdata import PASSWORD, base_data

API = "/api/v1"


class AnonymousScenario(APITestCase):
    """비로그인 사용자: 조회는 되고, 쓰기·분석 기능은 401."""

    @classmethod
    def setUpTestData(cls):
        cls.d = base_data()

    def test_public_pages_are_readable(self):
        d = self.d
        for url in [
            "/dashboard/summary/", "/process-steps/", "/lots/", f"/lots/{d['lot'].id}/",
            "/wafers/", "/wafers/?with_map=true", f"/wafers/{d['w1'].id}/",
            "/reports/", f"/reports/{d['report'].id}/", f"/reports/{d['report'].id}/comments/",
            f"/reports/{d['report'].id}/related/", "/recommendations/reports/",
            f"/users/{d['author'].username}/",
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(API + url).status_code, status.HTTP_200_OK)

    def test_login_required_features_return_401(self):
        d = self.d
        rid, wid = d["report"].id, d["w1"].id
        cases = [
            ("get", "/accounts/me/", None),
            ("get", "/secom/summary/", None),
            ("get", "/secom/variables/", None),
            ("get", f"/wafers/{wid}/similar/", None),
            ("post", f"/wafers/{wid}/bookmark/", None),
            ("get", f"/wafers/{wid}/ai-reports/", None),
            ("post", f"/wafers/{wid}/ai-reports/", {}),
            ("post", "/ai/report-drafts/", {"mode": "draft", "memo": "메모"}),
            ("post", "/reports/", {"title": "x", "failure_type": "Center", "symptom": "x"}),
            ("patch", f"/reports/{rid}/", {"title": "바꿈"}),
            ("delete", f"/reports/{rid}/", None),
            ("post", f"/reports/{rid}/like/", None),
            ("post", f"/reports/{rid}/bookmark/", None),
            ("post", f"/reports/{rid}/comments/", {"content": "x"}),
            ("patch", f"/reports/{rid}/comments/{d['comment'].id}/", {"content": "x"}),
            ("delete", f"/reports/{rid}/comments/{d['comment'].id}/", None),
            ("post", f"/users/{d['author'].username}/follow/", None),
        ]
        for method, url, body in cases:
            with self.subTest(method=method, url=url):
                res = getattr(self.client, method)(API + url, body, format="json")
                self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        # 아무것도 바뀌지 않았다
        self.assertEqual(CaseReport.objects.count(), 1)
        self.assertEqual(Comment.objects.count(), 1)

    def test_view_count_increases_on_detail(self):
        url = f"{API}/reports/{self.d['report'].id}/"
        first = self.client.get(url).data["view_count"]
        self.assertEqual(self.client.get(url).data["view_count"], first + 1)


class JwtFlowScenario(APITestCase):
    """로그인 → 토큰 갱신(회전) → 로그아웃(폐기) 흐름."""

    @classmethod
    def setUpTestData(cls):
        cls.d = base_data()

    def login(self):
        res = self.client.post(f"{API}/accounts/token/", {"username": "author", "password": PASSWORD})
        self.assertEqual(res.status_code, 200)
        return res.data

    def test_wrong_password_is_401(self):
        res = self.client.post(f"{API}/accounts/token/", {"username": "author", "password": "틀림"})
        self.assertEqual(res.status_code, 401)

    def test_access_token_works_and_bad_token_is_401(self):
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get(f"{API}/accounts/me/").data["username"], "author")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
        self.assertEqual(self.client.get(f"{API}/accounts/me/").status_code, 401)

    def test_refresh_rotates_and_old_refresh_is_rejected(self):
        tokens = self.login()
        res = self.client.post(f"{API}/accounts/token/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(res.status_code, 200)
        self.assertIn("refresh", res.data)  # ROTATE_REFRESH_TOKENS
        again = self.client.post(f"{API}/accounts/token/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(again.status_code, 401)  # BLACKLIST_AFTER_ROTATION

    def test_logout_blacklists_refresh(self):
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        res = self.client.post(f"{API}/accounts/logout/", {"refresh": tokens["refresh"]})
        self.assertEqual(res.status_code, 204)
        self.client.credentials()
        res = self.client.post(f"{API}/accounts/token/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(res.status_code, 401)

    def test_cannot_logout_someone_elses_refresh(self):
        author_tokens = self.login()
        other = self.client.post(f"{API}/accounts/token/", {"username": "other", "password": PASSWORD}).data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {other['access']}")
        res = self.client.post(f"{API}/accounts/logout/", {"refresh": author_tokens["refresh"]})
        self.assertEqual(res.status_code, 403)


class LoggedInScenario(APITestCase):
    """로그인한 일반 사용자(작성자가 아님)."""

    @classmethod
    def setUpTestData(cls):
        cls.d = base_data()

    def setUp(self):
        self.client.force_authenticate(self.d["other"])

    def test_member_features_open(self):
        d = self.d
        for url in ["/accounts/me/", "/secom/summary/", "/secom/variables/",
                    f"/wafers/{d['w1'].id}/similar/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(API + url).status_code, 200)

    def test_create_report_and_comment(self):
        res = self.client.post(f"{API}/reports/", {
            "title": "Center 사례", "failure_type": "Center", "wafer": self.d["w2"].id,
            "process_step": self.d["step"].id, "symptom": "중앙 불량",
            # 나머지 섹션(analysis 등)은 보내지 않아도 된다 — 4.3 에서 고친 부분
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["author"]["username"], "other")
        res = self.client.post(f"{API}/reports/{res.data['id']}/comments/", {"content": "좋아요"}, format="json")
        self.assertEqual(res.status_code, 201)

    def test_author_field_cannot_be_forged(self):
        res = self.client.post(f"{API}/reports/", {
            "title": "위장", "failure_type": "Center", "symptom": "x", "author": self.d["author"].id,
        }, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(CaseReport.objects.get(pk=res.data["id"]).author, self.d["other"])

    def test_report_validation(self):
        base = {"title": "검증", "failure_type": "Center", "symptom": "x"}
        cases = {
            "패턴 불일치": {**base, "wafer": self.d["w1"].id},  # w1 은 Edge-Ring
            "본문 없음": {"title": "검증", "failure_type": "Center"},
            "제목 100자 초과": {**base, "title": "가" * 101},
            "없는 패턴": {**base, "failure_type": "Unknown"},
        }
        for name, body in cases.items():
            with self.subTest(name):
                self.assertEqual(self.client.post(f"{API}/reports/", body, format="json").status_code, 400)

    def test_cannot_edit_or_delete_others_report_and_comment(self):
        d = self.d
        rid, cid = d["report"].id, d["comment"].id
        self.assertEqual(self.client.patch(f"{API}/reports/{rid}/", {"title": "x"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"{API}/reports/{rid}/").status_code, 403)
        self.assertEqual(self.client.patch(f"{API}/reports/{rid}/comments/{cid}/", {"content": "x"},
                                           format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"{API}/reports/{rid}/comments/{cid}/").status_code, 403)
        d["report"].refresh_from_db()
        self.assertEqual(d["report"].title, "Edge-Ring 사례")

    def test_like_bookmark_toggle(self):
        rid = self.d["report"].id
        for kind, state, count in [("like", "is_liked", "like_count"),
                                   ("bookmark", "is_bookmarked", "bookmark_count")]:
            with self.subTest(kind):
                res = self.client.post(f"{API}/reports/{rid}/{kind}/")
                self.assertEqual((res.status_code, res.data[state], res.data[count]), (201, True, 1))
                self.assertEqual(self.client.post(f"{API}/reports/{rid}/{kind}/").data[count], 1)  # 중복 없음
                self.assertTrue(self.client.get(f"{API}/reports/{rid}/").data[state])
                self.assertEqual(self.client.delete(f"{API}/reports/{rid}/{kind}/").status_code, 204)
                self.assertFalse(self.client.get(f"{API}/reports/{rid}/").data[state])

    def test_missing_report_is_404(self):
        self.assertEqual(self.client.post(f"{API}/reports/99999/like/").status_code, 404)
        self.assertEqual(self.client.get(f"{API}/reports/99999/").status_code, 404)

    def test_follow(self):
        self.assertEqual(self.client.post(f"{API}/users/author/follow/").status_code, 201)
        self.assertEqual(self.client.get(f"{API}/users/author/").data["follower_count"], 1)
        self.assertEqual(self.client.post(f"{API}/users/other/follow/").status_code, 400)  # 자기 자신

    def test_ai_requests_are_validated_before_calling_ai(self):
        self.assertEqual(self.client.post(f"{API}/ai/report-drafts/", {"mode": "draft", "memo": " "},
                                          format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}/ai/report-drafts/", {"mode": "x"},
                                          format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}/ai/report-drafts/",
                                          {"mode": "proofread", "sections": {"hack": "x"}},
                                          format="json").status_code, 400)


class AuthorScenario(APITestCase):
    """작성자 본인: 수정·삭제 가능."""

    @classmethod
    def setUpTestData(cls):
        cls.d = base_data()

    def setUp(self):
        self.client.force_authenticate(self.d["author"])

    def test_author_can_edit_and_delete_report(self):
        rid = self.d["report"].id
        res = self.client.patch(f"{API}/reports/{rid}/", {"result": "개선 확인"}, format="json")
        self.assertEqual((res.status_code, res.data["result"]), (200, "개선 확인"))
        # 웨이퍼를 바꾸면 패턴 검증이 다시 걸린다 (w2 = Center)
        res = self.client.patch(f"{API}/reports/{rid}/", {"wafer": self.d["w2"].id}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.delete(f"{API}/reports/{rid}/").status_code, 204)
        self.assertFalse(Comment.objects.exists())  # 댓글도 함께 삭제

    def test_author_can_edit_and_delete_comment(self):
        rid, cid = self.d["report"].id, self.d["comment"].id
        res = self.client.patch(f"{API}/reports/{rid}/comments/{cid}/", {"content": "수정"}, format="json")
        self.assertEqual((res.status_code, res.data["content"]), (200, "수정"))
        self.assertEqual(self.client.delete(f"{API}/reports/{rid}/comments/{cid}/").status_code, 204)

    def test_comment_url_must_match_report(self):
        other_report = CaseReport.objects.create(author=self.d["author"], title="다른 글", symptom="x",
                                                 analysis="", root_cause="", action="", result="")
        url = f"{API}/reports/{other_report.id}/comments/{self.d['comment'].id}/"
        self.assertEqual(self.client.patch(url, {"content": "x"}, format="json").status_code, 404)
