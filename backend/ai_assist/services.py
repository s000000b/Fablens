"""AI 기능 서비스 (FR-18, FR-19).

- GMS_API_KEY 가 있으면 GMS(OpenAI 호환 API)를 호출한다.
- 키가 없으면 '모의 응답(mock)'을 돌려준다. 화면·캐싱·검증 흐름을 키 없이 개발하기 위한 것이며,
  응답에 is_mock=true 와 안내 문구가 붙는다. 실제 분석 결과로 쓰면 안 된다.
- 모델 출력은 JSON 스키마를 검증하고, 실패하면 한 번 다시 요청한다 (NFR-07).
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter

from django.apps import apps
from django.conf import settings

from . import prompts

PROCESS_STEPS = ["포토", "식각", "증착", "CMP", "이온주입", "세정", "기타"]
CONFIDENCE = {"low", "medium"}
SECTIONS = ["symptom", "analysis", "root_cause", "action", "result"]
RING_NAMES = ["중심", "안쪽", "중간", "바깥", "가장자리"]
N_SECTORS = 8


class LLMError(Exception):
    """GMS 호출 실패 또는 형식이 맞지 않는 응답 (→ 502)."""


def is_mock() -> bool:
    return not settings.GMS_API_KEY


# ---------------------------------------------------------------- 근거 데이터
def top_zones(feature_vector, n=4):
    v = (feature_vector or [])[:40]
    if len(v) != len(RING_NAMES) * N_SECTORS:
        return []
    valid = [
        i for i, density in enumerate(v)
        if isinstance(density, (int, float)) and math.isfinite(density) and 0 < density <= 1
    ]
    ranked = sorted(valid, key=lambda i: -v[i])[:n]
    return [{"zone": f"{RING_NAMES[i // N_SECTORS]} 링·섹터 {i % N_SECTORS + 1}", "density": v[i]}
            for i in ranked]


def related_reports(wafer, n=3):
    """같은 패턴의 사례 글 요약. community 모델(WBS 2.6)이 없으면 빈 목록."""
    try:
        CaseReport = apps.get_model("community", "CaseReport")
    except LookupError:
        return []
    fields = {f.name for f in CaseReport._meta.get_fields()}
    if "failure_type" not in fields:
        return []
    qs = CaseReport.objects.filter(failure_type=wafer.failure_type).order_by("-id")[:n]
    return [{"title": r.title, "root_cause": getattr(r, "root_cause", "")[:200]} for r in qs]


def build_snapshot(wafer) -> dict:
    lot_patterns = Counter(wafer.lot.wafers.values_list("failure_type", flat=True))
    cells = Counter(c for row in (wafer.map_data or []) for c in row)
    die_count = cells[1] + cells[2]
    snapshot = {
        "wafer_id": wafer.id,
        "lot_name": wafer.lot.lot_name,
        "failure_type": wafer.failure_type,
        "yield_rate": cells[1] / die_count if die_count else None,
        "defect_count": cells[2],
        "die_count": die_count,
        "top_zones": top_zones(wafer.feature_vector) if cells[2] else [],
        "overall_defect_rate": cells[2] / die_count if die_count else None,
        "lot_patterns": dict(lot_patterns),
        "related_reports": related_reports(wafer),
    }
    snapshot["evidence_catalog"] = evidence_catalog(snapshot)
    return snapshot


def evidence_catalog(snapshot: dict) -> dict[str, str]:
    pattern = snapshot["failure_type"]
    if pattern == "none":
        pattern = "none (뚜렷한 불량 패턴 없음)"
    catalog = {
        "pattern": f"불량 패턴 라벨: {pattern}",
        "die_count": f"유효 다이 {snapshot['die_count']}개 중 불량 다이 {snapshot['defect_count']}개",
    }
    if snapshot["yield_rate"] is not None:
        catalog["yield"] = f"정상 다이 비율 {snapshot['yield_rate']:.2%}"
    for index, zone in enumerate(snapshot["top_zones"], start=1):
        catalog[f"zone_{index}"] = f"{zone['zone']} 불량 밀도 {zone['density']:.2%}"
    if snapshot["lot_patterns"]:
        distribution = ", ".join(
            f"{label} {count}장" for label, count in sorted(snapshot["lot_patterns"].items())
        )
        catalog["lot_patterns"] = f"같은 로트의 패턴 분포: {distribution}"
    return catalog


def observed_summary(snapshot: dict) -> str:
    catalog = snapshot["evidence_catalog"]
    facts = [catalog["pattern"], catalog["die_count"], catalog.get("yield", "수율 산출 불가")]
    if "zone_1" in catalog:
        facts.append(f"불량 밀도 상위 구역: {catalog['zone_1']}")
    elif snapshot["defect_count"]:
        facts.append("불량 밀도 상위 구역 정보 없음")
    return ". ".join(facts) + "."


# ---------------------------------------------------------------- 검증
def _parse_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise LLMError(f"JSON 형식이 아닙니다: {e}") from e
    if not isinstance(data, dict):
        raise LLMError("JSON 객체가 아닙니다.")
    return data


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_cause(data: dict, snapshot: dict) -> dict:
    hyps = data.get("hypotheses")
    if not isinstance(hyps, list) or len(hyps) > 3:
        raise LLMError("hypotheses 는 최대 3개 목록이어야 합니다.")
    if hyps and not snapshot["defect_count"]:
        raise LLMError("관측된 불량 다이가 없으면 가설을 생성할 수 없습니다.")
    catalog = snapshot["evidence_catalog"]
    seen = set()
    validated = []
    for h in hyps:
        if not isinstance(h, dict) or h.get("process_step") not in PROCESS_STEPS:
            raise LLMError("허용되지 않은 process_step")
        if h["process_step"] in seen:
            raise LLMError("공정 후보가 중복되었습니다.")
        confidence = h.get("confidence")
        if not isinstance(confidence, str) or confidence not in CONFIDENCE or not _text(h.get("reason")):
            raise LLMError("confidence 또는 reason 형식 오류")
        evidence = h.get("evidence")
        if not isinstance(evidence, list) or not evidence or not all(
            isinstance(key, str) and key in catalog for key in evidence
        ):
            raise LLMError("evidence 는 제공된 근거 식별자를 포함해야 합니다.")
        unique_evidence = list(dict.fromkeys(evidence))
        if confidence == "medium" and len(unique_evidence) < 2:
            raise LLMError("medium 확신도에는 복수의 관찰 근거가 필요합니다.")
        seen.add(h["process_step"])
        validated.append({
            "process_step": h["process_step"],
            "reason": h["reason"].strip(),
            "confidence": h["confidence"],
            "evidence": [catalog[key] for key in unique_evidence],
        })
    checks = data.get("next_checks")
    if not isinstance(checks, list) or not 1 <= len(checks) <= 5 or not all(_text(check) for check in checks):
        raise LLMError("next_checks 는 내용이 있는 확인 항목 1~5개여야 합니다.")
    return {
        "pattern_summary": observed_summary(snapshot),
        "hypotheses": validated,
        "next_checks": [check.strip() for check in checks],
    }


def validate_draft(data: dict) -> dict:
    sec = data.get("sections")
    if not isinstance(sec, dict) or not all(isinstance(sec.get(k), str) for k in SECTIONS):
        raise LLMError("sections 형식 오류")
    changes = data.get("changes", [])
    if not isinstance(changes, list) or not all(isinstance(change, str) for change in changes):
        raise LLMError("changes 형식 오류")
    return {"sections": {k: sec[k] for k in SECTIONS}, "changes": changes}


# ---------------------------------------------------------------- 모델 호출
def call_llm(system: str, user: str) -> tuple[str, int]:
    """GMS 호출 → (응답 텍스트, 사용 토큰 수). 실패하면 LLMError."""
    # 주소가 비어 있으면 SDK 기본값(api.openai.com)으로 키가 전송된다 → 호출하지 않고 막는다
    if not settings.GMS_BASE_URL or not settings.GMS_MODEL:
        raise LLMError("GMS_BASE_URL 또는 GMS_MODEL 이 .env 에 없습니다.")
    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.GMS_API_KEY, base_url=settings.GMS_BASE_URL, timeout=30)
        resp = client.chat.completions.create(
            model=settings.GMS_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_object"},
        )
    except Exception as e:  # noqa: BLE001 — 네트워크·인증·모델 오류를 모두 502로
        raise LLMError(f"GMS 호출 실패: {type(e).__name__}") from e
    usage = getattr(resp, "usage", None)
    content = resp.choices[0].message.content if resp.choices else ""
    return content or "", getattr(usage, "total_tokens", 0) or 0


def _call_with_retry(system: str, user: str, validator) -> tuple[dict, int]:
    """형식이 틀리면 한 번 더 요청한다. 두 번 다 틀리면 LLMError."""
    last, tokens = None, 0
    for _ in range(2):
        text, used = call_llm(system, user)
        tokens += used
        try:
            return validator(_parse_json(text)), tokens
        except LLMError as e:
            last = e
    raise LLMError(f"응답 형식 검증 실패 (2회): {last}")


# ---------------------------------------------------------------- 모의 응답
MOCK_STEPS = {
    "Center": ["CMP", "증착"], "Donut": ["증착", "CMP"], "Edge-Ring": ["식각", "증착"],
    "Edge-Loc": ["세정", "기타"], "Loc": ["포토", "기타"], "Scratch": ["CMP", "기타"],
    "Random": ["세정", "기타"], "Near-full": ["기타", "포토"], "none": [],
}
MOCK_NOTE = "모의 응답입니다 (GMS 키 미설정). 화면 개발용이며 실제 분석 결과가 아닙니다."


def _mock_cause(s: dict) -> dict:
    catalog = s["evidence_catalog"]
    evidence = [catalog["pattern"], catalog["die_count"]]
    if "zone_1" in catalog:
        evidence.append(catalog["zone_1"])
    steps = MOCK_STEPS.get(s["failure_type"], []) if s["defect_count"] else []
    return {
        "pattern_summary": f"[모의] {observed_summary(s)}",
        "hypotheses": [{"process_step": step, "reason": f"[모의] {s['failure_type']} 패턴에서 검토 후보로 둔 공정",
                        "evidence": evidence, "confidence": "low"} for step in steps],
        "next_checks": ["[모의] 같은 로트의 패턴 분포 확인", "[모의] 실제 GMS 키 설정 후 다시 생성"],
    }


def _mock_draft(mode: str, memo: str, sections: dict) -> dict:
    if mode == "draft":
        out = {k: "(작성 필요)" for k in SECTIONS}
        out["symptom"] = memo.strip() or "(작성 필요)"
        return {"sections": out, "changes": ["[모의] 메모를 현상(symptom)에 그대로 넣음"]}
    return {"sections": {k: (sections.get(k) or "(작성 필요)").strip() for k in SECTIONS},
            "changes": ["[모의] 문장 교정 없이 그대로 반환"]}


# ---------------------------------------------------------------- 외부에서 쓰는 함수
def generate_cause_report(wafer) -> tuple[dict, dict, str, int]:
    """(input_snapshot, output, model_name, tokens)"""
    snap = build_snapshot(wafer)
    if is_mock():
        return snap, _mock_cause(snap), "mock", 0
    observations = {key: value for key, value in snap.items()
                    if key not in ("evidence_catalog", "related_reports")}
    user = prompts.CAUSE_USER.format(
        observations=json.dumps(observations, ensure_ascii=False),
        evidence_catalog=json.dumps(snap["evidence_catalog"], ensure_ascii=False),
        related_reports=json.dumps(snap["related_reports"], ensure_ascii=False),
    )
    output, tokens = _call_with_retry(
        prompts.CAUSE_SYSTEM, user, lambda data: validate_cause(data, snap)
    )
    return snap, output, settings.GMS_MODEL, tokens


def draft_report(mode: str, memo: str = "", sections: dict | None = None) -> tuple[dict, str, int]:
    """(output, model_name, tokens)"""
    sections = sections or {}
    if is_mock():
        return _mock_draft(mode, memo, sections), "mock", 0
    user = json.dumps({"mode": mode, "memo": memo, "sections": sections}, ensure_ascii=False)
    output, tokens = _call_with_retry(prompts.DRAFT_SYSTEM, user, validate_draft)
    return output, settings.GMS_MODEL, tokens
