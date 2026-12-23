import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

from fab.models import Lot, Wafer

from . import prompts, services
from .models import AIReport

GOOD = ('{"hypotheses": [{"process_step": "식각", '
        '"reason": "외곽 밀도 높음", "evidence": ["pattern", "zone_1"], "confidence": "medium"}], "next_checks": ["로트 확인"]}')
BAD = '{"pattern_summary": "x", "hypotheses": [{"process_step": "레이저", "reason": "r", "confidence": "high"}]}'


@override_settings(GMS_API_KEY="")
class AIApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        lot = Lot.objects.create(lot_name="lotA", wafer_count=1, avg_yield=0.8)
        cls.wafer = Wafer.objects.create(lot=lot, wafer_index=1, die_size=4, map_data=[[0, 1], [2, 1]],
                                         height=2, width=2, failure_type="Edge-Ring", yield_rate=0.6667,
                                         defect_count=1, feature_vector=[0.0] * 39 + [0.5, 0.25])
        cls.user = get_user_model().objects.create_user("tester", password="pw-12345!")
        cls.url = f"/api/v1/wafers/{cls.wafer.id}/ai-reports/"

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.user)

    def test_login_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(self.url).status_code, 401)

    def test_mock_create_then_cache_then_regenerate(self):
        self.assertEqual(self.client.get(self.url).status_code, 404)
        r1 = self.client.post(self.url, {}, format="json")
        self.assertEqual(r1.status_code, 201)
        self.assertTrue(r1.data["is_mock"])
        self.assertFalse(r1.data["cached"])
        self.assertEqual(r1.data["input_snapshot"]["die_count"], 3)
        self.assertEqual(r1.data["prompt_version"], "v2")
        self.assertAlmostEqual(r1.data["input_snapshot"]["yield_rate"], 2 / 3)
        self.assertAlmostEqual(r1.data["input_snapshot"]["overall_defect_rate"], 1 / 3)
        self.assertEqual(r1.data["input_snapshot"]["top_zones"][0]["zone"], "가장자리 링·섹터 8")
        r2 = self.client.post(self.url, {}, format="json")
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.data["cached"])
        self.assertEqual(r2.data["id"], r1.data["id"])
        r3 = self.client.post(self.url, {"regenerate": True}, format="json")
        self.assertEqual(r3.status_code, 201)
        self.assertEqual(AIReport.objects.count(), 2)
        self.assertEqual(self.client.get(self.url).data["id"], r3.data["id"])

    @override_settings(GMS_API_KEY="test-key", GMS_MODEL="test-model")
    def test_real_mode_validates_and_retries(self):
        with mock.patch.object(services, "call_llm", side_effect=[(BAD, 10), (GOOD, 20)]) as m:
            r = self.client.post(self.url, {}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(m.call_count, 2)  # 첫 응답이 형식 오류 → 한 번 재시도
        self.assertEqual(r.data["model_name"], "test-model")
        self.assertEqual(r.data["total_tokens"], 30)
        self.assertEqual(r.data["output"]["hypotheses"][0]["process_step"], "식각")
        self.assertIn("가장자리 링·섹터 8 불량 밀도 50.00%", r.data["output"]["hypotheses"][0]["evidence"])
        self.assertIn("유효 다이 3개 중 불량 다이 1개", r.data["output"]["pattern_summary"])
        self.assertIn("[참고 사례 - 미검증]", m.call_args.args[1])

    @override_settings(GMS_API_KEY="test-key", GMS_MODEL="test-model")
    def test_real_mode_two_bad_answers_502(self):
        with mock.patch.object(services, "call_llm", return_value=(BAD, 5)):
            r = self.client.post(self.url, {}, format="json")
        self.assertEqual(r.status_code, 502)
        self.assertEqual(AIReport.objects.count(), 0)  # 검증 실패 결과는 저장하지 않음

    @override_settings(GMS_API_KEY="test-key", GMS_MODEL="test-model")
    def test_real_mode_network_error_502(self):
        with mock.patch.object(services, "call_llm", side_effect=services.LLMError("GMS 호출 실패: Timeout")):
            self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 502)

    def test_throttle_counts_only_real_calls(self):
        with mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"ai": "2/day"}):
            self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 201)  # 1회
            self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 200)  # 캐시: 안 셈
            self.assertEqual(self.client.post(self.url, {"regenerate": True}, format="json").status_code, 201)  # 2회
            self.assertEqual(self.client.post(self.url, {"regenerate": True}, format="json").status_code, 429)

    def test_draft_and_proofread(self):
        r = self.client.post("/api/v1/ai/report-drafts/", {"mode": "draft", "memo": "외곽 불량 증가"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["sections"]["symptom"], "외곽 불량 증가")
        self.assertEqual(r.data["sections"]["result"], "(작성 필요)")
        r = self.client.post("/api/v1/ai/report-drafts/", {"mode": "proofread", "sections": {"symptom": " 현상 "}}, format="json")
        self.assertEqual(r.data["sections"]["symptom"], "현상")

    def test_draft_validation(self):
        url = "/api/v1/ai/report-drafts/"
        self.assertEqual(self.client.post(url, {"mode": "draft", "memo": " "}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"mode": "proofread", "sections": {"x": "y"}}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"mode": "other"}, format="json").status_code, 400)

    @override_settings(GMS_API_KEY="test-key", GMS_BASE_URL="", GMS_MODEL="test-model")
    def test_missing_base_url_never_calls_sdk(self):
        with mock.patch("openai.OpenAI") as sdk:
            with self.assertRaises(services.LLMError):
                services.call_llm("s", "u")
        sdk.assert_not_called()  # 키가 기본 주소(api.openai.com)로 나가지 않음

    def test_validator_rejects_unknown_step(self):
        snapshot = services.build_snapshot(self.wafer)
        with self.assertRaises(services.LLMError):
            services.validate_cause(services._parse_json(BAD), snapshot)
        data = services._parse_json("```json\n" + GOOD + "\n```")
        self.assertEqual(services.validate_cause(data, snapshot)["hypotheses"][0]["confidence"], "medium")

    def test_v2_rejects_unverified_evidence_and_unsupported_confidence(self):
        snapshot = services.build_snapshot(self.wafer)
        for fields in (
            {"evidence": ["zone_999"]},
            {"evidence": []},
            {"evidence": [{"fabricated": "value"}]},
            {"evidence": ["pattern", "pattern"]},
            {"confidence": "high"},
            {"confidence": []},
        ):
            with self.subTest(fields=fields):
                data = json.loads(GOOD)
                data["hypotheses"][0].update(fields)
                with self.assertRaises(services.LLMError):
                    services.validate_cause(data, snapshot)
        data = json.loads(GOOD)
        data["next_checks"] = [""]
        with self.assertRaises(services.LLMError):
            services.validate_cause(data, snapshot)

    def test_summary_is_built_from_observed_cells_and_none_can_have_defects(self):
        self.wafer.failure_type = "none"
        snapshot = services.build_snapshot(self.wafer)
        data = json.loads(GOOD)
        data["pattern_summary"] = "Unsupported 99% yield"
        report = services.validate_cause(data, snapshot)
        self.assertNotIn("99%", report["pattern_summary"])
        self.assertIn("불량 다이 1개", report["pattern_summary"])
        self.assertIn("66.67%", report["pattern_summary"])
        self.assertIn("뚜렷한 불량 패턴 없음", report["pattern_summary"])

    def test_empty_map_reports_unavailable_yield_without_forcing_cause(self):
        self.wafer.map_data = [[0, 0], [0, 0]]
        snapshot, output, model_name, _ = services.generate_cause_report(self.wafer)
        self.assertEqual(model_name, "mock")
        self.assertIsNone(snapshot["yield_rate"])
        self.assertIsNone(snapshot["overall_defect_rate"])
        self.assertEqual(snapshot["top_zones"], [])
        self.assertEqual(output["hypotheses"], [])
        self.assertIn("수율 산출 불가", output["pattern_summary"])
        with self.assertRaises(services.LLMError):
            services.validate_cause(json.loads(GOOD), snapshot)

    def test_v2_cache_is_separate_from_old_version_and_mock(self):
        AIReport.objects.create(
            wafer=self.wafer, prompt_version="v1", model_name="mock",
            input_snapshot={}, output={},
        )
        self.assertEqual(self.client.get(self.url).status_code, 404)
        mock_report = self.client.post(self.url, {}, format="json")
        self.assertEqual(mock_report.status_code, 201)
        with override_settings(GMS_API_KEY="test-key", GMS_MODEL="test-model"):
            self.assertEqual(self.client.get(self.url).status_code, 404)
            with mock.patch.object(services, "call_llm", return_value=(GOOD, 10)):
                real = self.client.post(self.url, {}, format="json")
            self.assertEqual(real.status_code, 201)
            self.assertFalse(real.data["is_mock"])
            self.assertEqual(real.data["prompt_version"], prompts.PROMPT_VERSION)
            self.assertEqual(self.client.get(self.url).data["id"], real.data["id"])
        self.assertEqual(self.client.get(self.url).data["id"], mock_report.data["id"])

    def test_draft_rejects_malformed_changes(self):
        sections = {key: "" for key in services.SECTIONS}
        for changes in ("not a list", None, [17]):
            with self.subTest(changes=changes):
                with self.assertRaises(services.LLMError):
                    services.validate_draft({"sections": sections, "changes": changes})
