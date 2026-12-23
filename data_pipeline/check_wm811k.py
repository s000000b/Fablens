"""WM-811K(LSWMD.pkl) 로드 사전 검증 → docs/data-check.md 의 WM-811K 섹션 작성.

사용법 (저장소 루트에서):
    python data_pipeline/check_wm811k.py                  # 기본 경로 data_pipeline/raw/LSWMD.pkl
    python data_pipeline/check_wm811k.py 경로/LSWMD.pkl

보안: pickle 파일은 열 때 그 안의 코드가 실행될 수 있다. 그래서 이 스크립트는
numpy·pandas의 데이터 클래스만 허용하는 '제한된 언피클러'로 연다.
허용 목록 밖의 객체가 들어 있으면 로드를 중단하고 그 이름을 기록한다.
그래도 파일은 Kaggle 공식 페이지에서 받은 것만 사용한다.
"""
from __future__ import annotations

import _compat_pickle
import hashlib
import pickle
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.compat import pickle_compat

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _report import REPO_ROOT, env_line, md_table, write_section  # noqa: E402

DEFAULT_PATH = REPO_ROOT / "data_pipeline" / "raw" / "LSWMD.pkl"
KEY = "wm811k"

# ---------------------------------------------------------------- 제한된 언피클러
SAFE_PREFIXES = ("numpy", "pandas", "collections", "datetime", "copyreg", "_codecs")
SAFE_BUILTINS = {
    "object", "list", "dict", "tuple", "set", "frozenset", "slice", "complex",
    "int", "float", "str", "bytes", "bytearray", "bool", "range",
}
BLOCKED_WORDS = ("load", "read", "eval", "exec", "system", "open", "popen", "import", "compile")

# 아주 오래된 pandas로 저장된 pickle의 옛 경로 → 현재 경로
LEGACY_MAP = {
    ("pandas.indexes.base", "Index"): ("pandas.core.indexes.base", "Index"),
    ("pandas.indexes.base", "_new_Index"): ("pandas.core.indexes.base", "_new_Index"),
    ("pandas.indexes.range", "RangeIndex"): ("pandas.core.indexes.range", "RangeIndex"),
    ("pandas.indexes.numeric", "Int64Index"): ("pandas.core.indexes.base", "Index"),
    ("pandas.indexes.numeric", "Float64Index"): ("pandas.core.indexes.base", "Index"),
    ("pandas.indexes.multi", "MultiIndex"): ("pandas.core.indexes.multi", "MultiIndex"),
    ("pandas.core.index", "Index"): ("pandas.core.indexes.base", "Index"),
    ("pandas.core.index", "_new_Index"): ("pandas.core.indexes.base", "_new_Index"),
    ("pandas.core.internals", "BlockManager"): ("pandas.core.internals.managers", "BlockManager"),
}

seen_classes: Counter = Counter()


class SafeUnpickler(pickle_compat.Unpickler):
    def find_class(self, module: str, name: str):
        # 파이썬 2로 저장된 pickle의 옛 이름(__builtin__, copy_reg 등)을 파이썬 3 이름으로 바꾼다
        if (module, name) in _compat_pickle.NAME_MAPPING:
            module, name = _compat_pickle.NAME_MAPPING[(module, name)]
        elif module in _compat_pickle.IMPORT_MAPPING:
            module = _compat_pickle.IMPORT_MAPPING[module]
        module, name = LEGACY_MAP.get((module, name), (module, name))
        if module.startswith("pandas.indexes"):
            module = module.replace("pandas.indexes", "pandas.core.indexes", 1)
        ok = (
            (module == "builtins" and name in SAFE_BUILTINS)
            or (module.startswith(SAFE_PREFIXES)
                and not any(w in name.lower() for w in BLOCKED_WORDS))
        )
        if not ok:
            raise pickle.UnpicklingError(f"허용되지 않은 객체: {module}.{name}")
        seen_classes[f"{module}.{name}"] += 1
        return super().find_class(module, name)


def safe_load(path: Path):
    with open(path, "rb") as f:
        return SafeUnpickler(f, encoding="latin1").load()


# ---------------------------------------------------------------- 보조 함수
def first_value(x):
    """failureType / trainTestLabel 셀은 [['Center']] 같은 배열이거나 빈 배열이다."""
    try:
        arr = np.asarray(x, dtype=object).ravel()
    except Exception:
        return x if x not in (None, "") else None
    return arr[0] if arr.size else None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- 검증
def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    lines = ["## 1. WM-811K (LSWMD.pkl)", "", env_line()]

    if not path.exists():
        lines += [
            f"- 파일 경로: `{path}`",
            "- **결과: 차단 — 파일 없음.** Kaggle에서 LSWMD.pkl을 받아 위 경로에 둔 뒤 다시 실행한다.",
        ]
        print(write_section(KEY, "\n".join(lines)))
        return 1

    size_mb = path.stat().st_size / 1024 / 1024
    lines += [f"- 파일: `{path.name}` · {size_mb:,.1f} MB · SHA-256 `{sha256(path)[:16]}…`"]
    print(f"[1/4] 로드 중… ({size_mb:,.0f} MB, 몇 분 걸릴 수 있음)")
    t0 = time.time()
    try:
        df = safe_load(path)
    except Exception as e:  # noqa: BLE001
        lines += [
            f"- **결과: 로드 실패** ({time.time() - t0:.0f}초)",
            f"- 오류: `{type(e).__name__}: {e}`",
            "",
            "```",
            traceback.format_exc(limit=4).strip(),
            "```",
        ]
        print(write_section(KEY, "\n".join(lines)))
        return 1
    lines += [f"- **결과: 로드 성공** ({time.time() - t0:.0f}초) · 객체 타입 `{type(df).__name__}`"]
    if not isinstance(df, pd.DataFrame):
        lines += ["- DataFrame이 아니라서 검증을 중단한다."]
        print(write_section(KEY, "\n".join(lines)))
        return 1

    # 1) 기본 구조
    print("[2/4] 구조 확인")
    lines += ["", "### 1-1. 기본 구조", "", f"- 행 수: **{len(df):,}**", f"- 컬럼: {', '.join(f'`{c}`' for c in df.columns)}", ""]
    lines += [md_table(["컬럼", "dtype", "첫 행 값 예시"],
                       [[c, str(df[c].dtype), repr(df[c].iloc[0])[:60].replace("|", "/")] for c in df.columns if c != "waferMap"])]

    # 원본 데이터는 컬럼 이름이 'trianTestLabel'로 오타가 나 있다 → 같은 컬럼으로 취급
    tt_col = "trainTestLabel" if "trainTestLabel" in df.columns else ("trianTestLabel" if "trianTestLabel" in df.columns else None)
    if tt_col == "trianTestLabel":
        lines += ["", "- 참고: 원본 컬럼 이름이 `trianTestLabel`(철자 오류)이다. 적재 스크립트에서 이 이름으로 읽는다."]
    expected = ["waferMap", "dieSize", "lotName", "waferIndex", "failureType"]
    missing = [c for c in expected if c not in df.columns] + ([] if tt_col else ["trainTestLabel"])
    if missing:
        lines += ["", f"- **명세서 기대 컬럼 중 없는 것: {missing}** — 이후 항목 일부를 건너뛴다."]

    # 2) 라벨
    print("[3/4] 라벨·맵 확인")
    if "failureType" in df.columns:
        ft = df["failureType"].map(first_value)
        counts = ft.value_counts(dropna=False)
        labeled = ft.notna()
        lines += ["", "### 1-2. 불량 패턴 라벨 (`failureType`)", "",
                  f"- 라벨 있음: **{labeled.sum():,}** / 라벨 없음: {(~labeled).sum():,}", ""]
        lines += [md_table(["라벨 (원본 표기 그대로)", "웨이퍼 수"],
                           [[("(없음)" if pd.isna(k) else f"`{k}`"), f"{v:,}"] for k, v in counts.items()])]
    else:
        ft, labeled = None, pd.Series(False, index=df.index)

    if tt_col:
        tt = df[tt_col].map(first_value).value_counts(dropna=False)
        lines += ["", f"### 1-3. 학습/평가 구분 (`{tt_col}`)", "",
                  md_table(["값", "웨이퍼 수"], [[("(없음)" if pd.isna(k) else f"`{k}`"), f"{v:,}"] for k, v in tt.items()])]

    # 3) 웨이퍼 맵
    if "waferMap" in df.columns:
        shapes = df["waferMap"].map(lambda m: np.shape(m))
        top = Counter(shapes).most_common(8)
        rng = np.random.default_rng(0)
        idx = rng.choice(len(df), size=min(3000, len(df)), replace=False)
        vals: Counter = Counter()
        for m in df["waferMap"].iloc[idx]:
            u, c = np.unique(np.asarray(m), return_counts=True)
            vals.update(dict(zip(u.tolist(), c.tolist())))
        hs = [s[0] for s in shapes if len(s) == 2]
        ws = [s[1] for s in shapes if len(s) == 2]
        lines += ["", "### 1-4. 웨이퍼 맵 (`waferMap`)", "",
                  f"- 배열 크기 종류: {shapes.nunique():,}가지 · 세로 {min(hs)}~{max(hs)} · 가로 {min(ws)}~{max(ws)}",
                  f"- 2차원이 아닌 배열: {sum(1 for s in shapes if len(s) != 2):,}개", "",
                  md_table(["많이 나오는 크기 (세로, 가로)", "웨이퍼 수"], [[str(s), f"{n:,}"] for s, n in top]), "",
                  f"- 셀 값 분포 (무작위 {len(idx):,}장 표본): " + ", ".join(f"`{k}` {v:,}" for k, v in sorted(vals.items())),
                  "- 기대값: 0=빈 영역, 1=정상 다이, 2=불량 다이" + (" → **일치**" if set(vals) <= {0, 1, 2} else " → **불일치, 확인 필요**")]

        # 4) 수율 (라벨 있는 웨이퍼)
        def yield_rate(m):
            a = np.asarray(m)
            good, bad = int((a == 1).sum()), int((a == 2).sum())
            return good / (good + bad) if good + bad else np.nan
        lab_idx = np.flatnonzero(labeled.to_numpy())
        sample = lab_idx if len(lab_idx) <= 20000 else rng.choice(lab_idx, 20000, replace=False)
        yr = df["waferMap"].iloc[sample].map(yield_rate)
        lines += ["", "### 1-5. 수율 (정상 ÷ (정상 + 불량), 라벨 있는 웨이퍼 " + f"{len(sample):,}장)", "",
                  f"- 평균 {yr.mean():.3f} · 중앙값 {yr.median():.3f} · 최소 {yr.min():.3f} · 최대 {yr.max():.3f} · 계산 불가 {yr.isna().sum():,}"]
        if ft is not None:
            by = pd.DataFrame({"t": ft.iloc[sample].to_numpy(), "y": yr.to_numpy()}).groupby("t")["y"].mean()
            lines += ["", md_table(["패턴", "평균 수율"], [[f"`{k}`", f"{v:.3f}"] for k, v in by.items()])]

    # 5) 로트·샘플링 가능성
    print("[4/4] 로트·샘플링 확인")
    if {"lotName", "waferIndex"} <= set(df.columns):
        lab = df[labeled.to_numpy()]
        per_lot = lab.groupby("lotName").size()
        dup = lab.duplicated(["lotName", "waferIndex"]).sum()
        lines += ["", "### 1-6. 로트 구조 (라벨 있는 웨이퍼 기준)", "",
                  f"- 로트 수: {lab['lotName'].nunique():,} · 로트당 웨이퍼 수 평균 {per_lot.mean():.1f} (최소 {per_lot.min()}, 최대 {per_lot.max()})",
                  f"- `lotName` 길이 최대 {lab['lotName'].astype(str).str.len().max()}자 → Lot.lot_name CharField(20) " + ("충분" if lab['lotName'].astype(str).str.len().max() <= 20 else "**부족, 길이 늘려야 함**"),
                  f"- `waferIndex` 범위 {lab['waferIndex'].min():g}~{lab['waferIndex'].max():g}",
                  f"- (lotName, waferIndex) 중복: **{dup:,}건** → UniqueConstraint " + ("가능" if dup == 0 else "**불가, 처리 방식 결정 필요**")]
        if ft is not None:
            lab_ft = ft[labeled]
            patterns = lab_ft.unique()
            lots_by_pattern = lab.assign(t=lab_ft.to_numpy()).groupby("t")["lotName"].nunique()
            lines += ["", f"- 패턴 종류: {len(patterns)}종 → 목표(9종) " + ("충족" if len(patterns) >= 9 else "**미달**"), "",
                      md_table(["패턴", "포함된 로트 수"], [[f"`{k}`", f"{v:,}"] for k, v in lots_by_pattern.items()]),
                      "", "- 약 1,000장 · 9종 포함 샘플링 가능 여부: " +
                      ("가능 (모든 패턴이 여러 로트에 걸쳐 존재)" if lots_by_pattern.min() >= 3 else "패턴별 로트 수 확인 필요")]

    if "dieSize" in df.columns:
        lines += ["", f"- `dieSize` 범위: {df['dieSize'].min():g} ~ {df['dieSize'].max():g}"]

    lines += ["", "### 1-7. 로드에 사용된 객체 (제한 언피클러 기록)", "",
              ", ".join(f"`{k}`" for k in sorted(seen_classes)) or "(없음)"]
    print(write_section(KEY, "\n".join(lines)))
    print("완료 → docs/data-check.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
