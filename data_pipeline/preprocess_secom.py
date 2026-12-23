"""SECOM 전처리 (WBS 2.3) → Django fixture + 결과 리포트.

사용법 (저장소 루트, 데이터용 .venv 에서):
    python data_pipeline/preprocess_secom.py
    python data_pipeline/preprocess_secom.py --top 20

입력: data_pipeline/raw/secom/secom.data, secom_labels.data (check_secom.py 가 받아 둔 파일)
출력:
    backend/fixtures/analytics_secomsample.json      샘플 1,567개
    backend/fixtures/analytics_processvariable.json  변수 590개 통계
    docs/data-preprocess.md 의 'SECOM' 섹션 (자동 작성)

계산 기준 (기획서 3.2):
    - 결측률 50% 초과 또는 분산 0 변수는 관리도 계산에서 제외 (is_selected 후보에서 빠짐)
    - UCL/LCL = Pass 샘플 평균 ± 3σ
    - 중요도 = Pass/Fail 두 그룹 평균 차이의 Welch t 통계량 절댓값 |t|
    - 후보 변수 중 중요도 상위 N개(기본 20)를 핵심 변수(is_selected)로 지정
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import platform
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _report import REPO_ROOT, md_table, write_section  # noqa: E402

HEADER = "# 데이터 전처리 결과\n\n> `data_pipeline/preprocess_*.py` 실행 결과로 자동 작성된다. 숫자를 손으로 고치지 않는다.\n"

RAW = REPO_ROOT / "data_pipeline" / "raw" / "secom"
FIXTURES = REPO_ROOT / "backend" / "fixtures"
REPORT = REPO_ROOT / "docs" / "data-preprocess.md"
# 원본 측정 시각의 시간대는 공개되어 있지 않다. 프로젝트 시간대(Asia/Seoul)로 저장해
# 화면에 원본 문자열과 같은 시각이 보이도록 한다.
TZ_SUFFIX = "+09:00"


def load():
    X = pd.read_csv(RAW / "secom.data", sep=r"\s+", header=None)
    lines = (RAW / "secom_labels.data").read_text(encoding="utf-8", errors="replace").splitlines()
    rows = []
    for ln in lines:
        m = re.match(r'^\s*(-?1)\s+"?([^"]+?)"?\s*$', ln)
        if m:
            rows.append((int(m.group(1)), m.group(2)))
    L = pd.DataFrame(rows, columns=["label", "ts"])
    L["measured_at"] = pd.to_datetime(L["ts"], format="%d/%m/%Y %H:%M:%S")
    if len(X) != len(L):
        raise SystemExit(f"측정값 {len(X)}행과 라벨 {len(L)}행의 개수가 다릅니다.")
    return X, L


def welch_t(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2:
        return 0.0
    va, vb = a.var(ddof=1), b.var(ddof=1)
    denom = math.sqrt(va / len(a) + vb / len(b))
    return abs(a.mean() - b.mean()) / denom if denom > 0 else 0.0


def num(v, nd=6):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), nd)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=20)
    a = ap.parse_args()

    print("[1/3] 로드")
    X, L = load()
    is_fail = (L["label"] == 1).to_numpy()
    arr = X.to_numpy(dtype=float)

    print("[2/3] 변수 통계")
    variables = []
    for i in range(arr.shape[1]):
        col = arr[:, i]
        missing = float(np.isnan(col).mean())
        vals = col[~np.isnan(col)]
        constant = len(np.unique(vals)) <= 1
        eligible = missing <= 0.5 and not constant
        p = col[~is_fail]
        p = p[~np.isnan(p)]
        mean = float(p.mean()) if len(p) else float("nan")
        std = float(p.std(ddof=1)) if len(p) > 1 else float("nan")
        imp = welch_t(col[is_fail], col[~is_fail]) if eligible else 0.0
        variables.append(dict(index=i, missing_rate=round(missing, 4), is_constant=bool(constant),
                              mean=num(mean) if eligible else None, std=num(std) if eligible else None,
                              ucl=num(mean + 3 * std) if eligible else None,
                              lcl=num(mean - 3 * std) if eligible else None,
                              importance=round(imp, 4), eligible=eligible))
    ranked = sorted((v for v in variables if v["eligible"]), key=lambda v: -v["importance"])
    top_idx = {v["index"] for v in ranked[: a.top]}

    print("[3/3] 저장")
    FIXTURES.mkdir(parents=True, exist_ok=True)
    samples = [{
        "model": "analytics.secomsample", "pk": i + 1,
        "fields": {
            "sample_no": i + 1,
            "measured_at": L["measured_at"].iloc[i].strftime("%Y-%m-%dT%H:%M:%S") + TZ_SUFFIX,
            "is_fail": bool(is_fail[i]),
            "features": [num(v) for v in arr[i]],
        },
    } for i in range(len(arr))]
    pvars = [{
        "model": "analytics.processvariable", "pk": v["index"] + 1,
        "fields": {k: v[k] for k in ("index", "missing_rate", "is_constant", "mean", "std", "ucl", "lcl", "importance")}
                  | {"is_selected": v["index"] in top_idx},
    } for v in variables]
    f1, f2 = FIXTURES / "analytics_secomsample.json", FIXTURES / "analytics_processvariable.json"
    f1.write_text(json.dumps(samples, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    f2.write_text(json.dumps(pvars, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # 핵심 변수의 관리 한계 이탈 횟수 (전체 샘플 기준)
    rows = []
    for v in ranked[: a.top]:
        col = arr[:, v["index"]]
        out = (col > v["ucl"]) | (col < v["lcl"])
        rows.append([v["index"], f"{v['importance']:.2f}", f"{v['missing_rate']:.1%}",
                     int(out.sum()), int((out & is_fail).sum())])
    import numpy, pandas  # noqa: E401
    body = "\n".join([
        "## SECOM 전처리 (WBS 2.3)", "",
        f"- 실행 시각: {dt.datetime.now():%Y-%m-%d %H:%M} · Python {platform.python_version()} · pandas {pandas.__version__} · numpy {numpy.__version__}",
        f"- 샘플 **{len(samples):,}개** (Fail {int(is_fail.sum()):,} / Pass {int((~is_fail).sum()):,}) · 변수 **{len(pvars)}개**",
        f"- 관리도 계산 대상(결측 50% 이하·분산>0): **{len(ranked)}개** · 핵심 변수(중요도 상위 {a.top}): {sorted(top_idx)}",
        f"- 측정 시각은 원본 문자열 그대로 `{TZ_SUFFIX}`(프로젝트 시간대)로 저장 — 원본 시간대는 공개되지 않음",
        "", "### 핵심 변수", "",
        md_table(["변수 번호", "중요도 |t|", "결측률", "관리 한계 이탈 샘플", "그중 Fail"], rows),
        "", "### 생성 파일", "",
        md_table(["파일", "건수", "크기"], [
            ["backend/fixtures/analytics_secomsample.json", len(samples), f"{f1.stat().st_size/1024/1024:,.2f} MB"],
            ["backend/fixtures/analytics_processvariable.json", len(pvars), f"{f2.stat().st_size/1024:,.1f} KB"],
        ]),
        "", "```", "python manage.py loaddata fixtures/analytics_secomsample.json fixtures/analytics_processvariable.json", "```",
        "", "- 변수의 실제 의미(장비·센서)는 익명화되어 있어 공정 이름을 붙이지 않는다.",
        "- 중요도는 두 그룹 평균 차이의 크기일 뿐, 원인을 뜻하지 않는다.",
    ])
    write_section("secom", body, report=REPORT, header=HEADER)
    print(f"완료 → 샘플 {len(samples):,}개, 변수 {len(pvars)}개, 핵심 변수 {len(top_idx)}개 · docs/data-preprocess.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
