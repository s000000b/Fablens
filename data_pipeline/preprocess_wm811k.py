"""WM-811K 전처리 (WBS 2.2) → Django fixture + 결과 리포트.

사용법 (저장소 루트, 데이터용 .venv 에서):
    python data_pipeline/preprocess_wm811k.py
    python data_pipeline/preprocess_wm811k.py --defect-per-pattern 85 --none 320 --seed 42

출력:
    backend/fixtures/fab_processstep.json   공정 단계 7개
    backend/fixtures/fab_lot.json           샘플에 포함된 로트
    backend/fixtures/fab_wafer.json         샘플 웨이퍼 (맵, 수율, 41차원 특징 벡터)
    docs/data-preprocess.md                 실제 실행 결과 요약 (자동 작성)

샘플링 방식 (docs/erd-review.md 6장):
    희귀 패턴부터 차례로, 그 패턴 웨이퍼가 많은 로트부터 골라 해당 패턴 웨이퍼를 담는다.
    정상(none)은 이미 고른 로트에서 먼저 채워, 로트 안에 정상·불량이 섞이도록 한다.
    같은 seed 면 언제 다시 실행해도 같은 결과가 나온다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import platform
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _report import REPO_ROOT, md_table, write_section  # noqa: E402
from check_wm811k import DEFAULT_PATH, first_value, safe_load, sha256  # noqa: E402

FIXTURES = REPO_ROOT / "backend" / "fixtures"
REPORT = REPO_ROOT / "docs" / "data-preprocess.md"

# 희귀한 패턴부터 (data-check.md의 패턴별 로트 수 기준)
PATTERN_ORDER = ["Near-full", "Donut", "Random", "Scratch", "Edge-Ring", "Center", "Loc", "Edge-Loc"]

PROCESS_STEPS = [
    ("PHOTO", "포토", "감광막 도포·노광·현상으로 회로 패턴을 만드는 공정"),
    ("ETCH", "식각", "필요 없는 막을 깎아 패턴을 남기는 공정"),
    ("DEPO", "증착", "웨이퍼 표면에 얇은 막을 입히는 공정"),
    ("CMP", "CMP", "화학적·기계적 연마로 표면을 평탄하게 만드는 공정"),
    ("IMPLANT", "이온주입", "불순물 이온을 넣어 전기적 특성을 만드는 공정"),
    ("CLEAN", "세정", "공정 사이 오염물·잔여물을 제거하는 공정"),
    ("ETC", "기타", "핸들링·검사 등 그 밖의 단계"),
]

N_RINGS, N_SECTORS = 5, 8


# ---------------------------------------------------------------- 계산
def wafer_stats(m: np.ndarray) -> tuple[int, int, float]:
    good, bad = int((m == 1).sum()), int((m == 2).sum())
    return good, bad, (good / (good + bad) if good + bad else 0.0)


def feature_vector(m: np.ndarray) -> list[float]:
    """5개 동심원 링 × 8개 섹터 = 40개 구역의 불량 밀도 + 전체 불량률 (41차원).

    밀도 = 구역 안 불량 다이 ÷ 구역 안 전체 다이. 다이가 없는 구역은 0.
    웨이퍼 크기가 달라도 같은 기준으로 비교할 수 있도록 반지름을 0~1로 정규화한다.
    """
    h, w = m.shape
    yy, xx = np.mgrid[0:h, 0:w]
    cy, cx = (h - 1) / 2, (w - 1) / 2
    r = np.sqrt(((yy - cy) / max(h / 2, 1)) ** 2 + ((xx - cx) / max(w / 2, 1)) ** 2)
    ring = np.minimum((r * N_RINGS).astype(int), N_RINGS - 1)
    ang = np.arctan2(yy - cy, xx - cx)  # -pi ~ pi
    sector = ((ang + math.pi) / (2 * math.pi) * N_SECTORS).astype(int) % N_SECTORS
    zone = ring * N_SECTORS + sector

    die = m > 0
    bad = m == 2
    total = np.bincount(zone[die], minlength=N_RINGS * N_SECTORS)
    defect = np.bincount(zone[bad], minlength=N_RINGS * N_SECTORS)
    dens = np.divide(defect, total, out=np.zeros(len(total)), where=total > 0)
    overall = bad.sum() / die.sum() if die.sum() else 0.0
    return [round(float(v), 4) for v in dens] + [round(float(overall), 4)]


# ---------------------------------------------------------------- 샘플링
def sample(df: pd.DataFrame, per_pattern: int, n_none: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    chosen: list[int] = []
    chosen_lots: list[str] = []

    for pat in PATTERN_ORDER:
        sub = df[df["failure_type"] == pat]
        # 그 패턴 웨이퍼가 많은 로트부터 (같은 개수면 무작위) → 로트 수를 줄여 로트 화면(P6)이 비지 않게
        counts = sub["lotName"].value_counts()
        tiebreak = pd.Series(rng.random(len(counts)), index=counts.index)
        lots = sorted(counts.index, key=lambda l: (-counts[l], tiebreak[l]))
        need = per_pattern
        for lot in lots:
            if need <= 0:
                break
            idx = sub.index[sub["lotName"] == lot].tolist()[:need]
            chosen += idx
            need -= len(idx)
            if lot not in chosen_lots:
                chosen_lots.append(lot)

    # 정상(none): 이미 고른 로트에서 먼저, 부족하면 다른 로트에서
    none = df[df["failure_type"] == "none"]
    in_lots = none[none["lotName"].isin(chosen_lots)]
    first = in_lots.sample(n=min(n_none, len(in_lots)), random_state=seed).index.tolist()
    rest_pool = none.drop(index=first)
    rest = rest_pool.sample(n=max(0, n_none - len(first)), random_state=seed).index.tolist() if n_none > len(first) else []
    chosen += first + rest
    return df.loc[sorted(set(chosen))]


# ---------------------------------------------------------------- 메인
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pkl", nargs="?", default=str(DEFAULT_PATH))
    ap.add_argument("--defect-per-pattern", type=int, default=85)
    ap.add_argument("--none", type=int, default=320)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    path = Path(a.pkl)

    print(f"[1/4] 로드 중… {path}")
    df = safe_load(path)
    tt_col = "trainTestLabel" if "trainTestLabel" in df.columns else "trianTestLabel"
    df["failure_type"] = df["failureType"].map(first_value)
    df["split"] = df[tt_col].map(first_value)
    df = df[df["failure_type"].notna()].copy()
    df["lotName"] = df["lotName"].astype(str)
    print(f"      라벨 있는 웨이퍼 {len(df):,}장")

    print("[2/4] 샘플링")
    s = sample(df, a.defect_per_pattern, a.none, a.seed)

    print("[3/4] 수율·특징 벡터 계산")
    wafers, lot_rows = [], {}
    for pk, (_, row) in enumerate(s.iterrows(), start=1):
        m = np.asarray(row["waferMap"]).astype(np.uint8)
        good, bad, y = wafer_stats(m)
        lot = row["lotName"]
        lot_rows.setdefault(lot, []).append(y)
        wafers.append({
            "model": "fab.wafer",
            "pk": pk,
            "fields": {
                "lot": None,  # 아래에서 로트 pk로 채움
                "_lot_name": lot,
                "wafer_index": int(row["waferIndex"]),
                "die_size": int(row["dieSize"]),
                "map_data": m.tolist(),
                "height": int(m.shape[0]),
                "width": int(m.shape[1]),
                "failure_type": str(row["failure_type"]),
                "split": str(row["split"]) if row["split"] in ("Training", "Test") else "",
                "yield_rate": round(y, 4),
                "defect_count": bad,
                "feature_vector": feature_vector(m),
            },
        })

    lot_pk = {name: i for i, name in enumerate(sorted(lot_rows), start=1)}
    lots = [{"model": "fab.lot", "pk": lot_pk[n],
             "fields": {"lot_name": n, "wafer_count": len(ys), "avg_yield": round(float(np.mean(ys)), 4)}}
            for n, ys in sorted(lot_rows.items())]
    for w in wafers:
        w["fields"]["lot"] = lot_pk[w["fields"].pop("_lot_name")]
    steps = [{"model": "fab.processstep", "pk": i, "fields": {"code": c, "name": n, "description": d}}
             for i, (c, n, d) in enumerate(PROCESS_STEPS, start=1)]

    print("[4/4] 저장")
    FIXTURES.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for name, data in [("fab_processstep.json", steps), ("fab_lot.json", lots), ("fab_wafer.json", wafers)]:
        p = FIXTURES / name
        p.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        sizes[name] = p.stat().st_size

    # 리포트
    cnt = Counter(w["fields"]["failure_type"] for w in wafers)
    ys = [w["fields"]["yield_rate"] for w in wafers]
    per_lot = [l["fields"]["wafer_count"] for l in lots]
    mixed = sum(1 for n, _ in lot_rows.items()
                if len({w["fields"]["failure_type"] for w in wafers if w["fields"]["lot"] == lot_pk[n]}) > 1)
    import numpy, pandas  # noqa: E401
    lines = [
        "## WM-811K 전처리 (WBS 2.2)", "",
        f"- 실행 시각: {dt.datetime.now():%Y-%m-%d %H:%M} · Python {platform.python_version()} · pandas {pandas.__version__} · numpy {numpy.__version__}",
        f"- 입력: `{path.name}` · SHA-256 `{sha256(path)[:16]}…` · 라벨 있는 웨이퍼 {len(df):,}장",
        f"- 옵션: 불량 패턴별 {a.defect_per_pattern}장, 정상(none) {a.none}장, seed {a.seed}",
        "", "### 샘플 결과", "",
        f"- 웨이퍼 **{len(wafers):,}장** · 로트 **{len(lots):,}개** (로트당 평균 {np.mean(per_lot):.1f}장, 최대 {max(per_lot)}장)",
        f"- 정상·불량이 섞인 로트: {mixed:,}개",
        f"- 수율 평균 {np.mean(ys):.3f} · 중앙값 {np.median(ys):.3f}", "",
        md_table(["패턴", "웨이퍼 수"], [[f"`{k}`", v] for k, v in sorted(cnt.items(), key=lambda x: -x[1])]),
        "", "### 생성 파일", "",
        md_table(["파일", "건수", "크기"], [
            ["backend/fixtures/fab_processstep.json", len(steps), f"{sizes['fab_processstep.json']/1024:,.1f} KB"],
            ["backend/fixtures/fab_lot.json", len(lots), f"{sizes['fab_lot.json']/1024:,.1f} KB"],
            ["backend/fixtures/fab_wafer.json", len(wafers), f"{sizes['fab_wafer.json']/1024/1024:,.2f} MB"],
        ]),
        "", "### 적재 방법", "",
        "```",
        "cd backend",
        "python manage.py migrate",
        "python manage.py loaddata fixtures/fab_processstep.json fixtures/fab_lot.json fixtures/fab_wafer.json",
        "```",
        "", "### 참고", "",
        "- 로트 수율(`avg_yield`)과 웨이퍼 수(`wafer_count`)는 **샘플에 포함된 웨이퍼 기준**이다. 원본 로트 전체 수율이 아니다.",
        "- 특징 벡터 41차원 = 5개 링 × 8개 섹터 불량 밀도 + 전체 불량률 (유사 웨이퍼 추천 FR-09에 사용).",
        "- 원본 데이터 출처: WM-811K (Wu et al., IEEE TSM 2015), 비상업 학습 목적.",
    ]
    write_section("wm811k", "\n".join(lines), report=REPORT, header="# 데이터 전처리 결과\n\n> `data_pipeline/preprocess_*.py` 실행 결과로 자동 작성된다. 숫자를 손으로 고치지 않는다.\n")
    print(f"완료 → 웨이퍼 {len(wafers):,}장, 로트 {len(lots):,}개 · {REPORT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
