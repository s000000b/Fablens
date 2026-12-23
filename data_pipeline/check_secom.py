"""UCI SECOM 구조 확인 (심화, F-D107) → docs/data-check.md 의 SECOM 섹션 작성.

사용법 (저장소 루트에서):
    python data_pipeline/check_secom.py

필요한 파일: data_pipeline/raw/secom/secom.data, secom_labels.data
없으면 UCI 공식 주소에서 secom.zip을 받아 풀기를 시도한다. (CC BY 4.0)
"""
from __future__ import annotations

import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _report import REPO_ROOT, env_line, md_table, write_section  # noqa: E402

RAW = REPO_ROOT / "data_pipeline" / "raw" / "secom"
UCI_ZIP = "https://archive.ics.uci.edu/static/public/179/secom.zip"
KEY = "secom"


def ensure_files() -> str | None:
    data, labels = RAW / "secom.data", RAW / "secom_labels.data"
    if data.exists() and labels.exists():
        return None
    RAW.mkdir(parents=True, exist_ok=True)
    try:
        print(f"SECOM 파일이 없어 UCI에서 내려받는 중: {UCI_ZIP}")
        with urllib.request.urlopen(UCI_ZIP, timeout=60) as r:
            buf = r.read()
        with zipfile.ZipFile(io.BytesIO(buf)) as z:
            for n in z.namelist():
                if n.endswith((".data", ".names")):
                    (RAW / Path(n).name).write_bytes(z.read(n))
    except Exception as e:  # noqa: BLE001
        return f"자동 다운로드 실패 (`{type(e).__name__}: {e}`). https://archive.ics.uci.edu/dataset/179/secom 에서 받아 `{RAW}`에 secom.data, secom_labels.data를 둔다."
    if not (data.exists() and labels.exists()):
        return "압축 안에 secom.data / secom_labels.data가 없음 — 파일 구성을 직접 확인한다."
    return None


def main() -> int:
    lines = ["## 2. SECOM (UCI, CC BY 4.0) — 심화", "", env_line(),
             "- 출처: https://archive.ics.uci.edu/dataset/179/secom"]
    err = ensure_files()
    if err:
        lines += [f"- **결과: 차단** — {err}"]
        print(write_section(KEY, "\n".join(lines)))
        return 1

    X = pd.read_csv(RAW / "secom.data", sep=r"\s+", header=None)
    # 라벨 파일 한 줄 예: -1 "19/07/2008 11:55:00"
    raw = (RAW / "secom_labels.data").read_text(encoding="utf-8", errors="replace").splitlines()
    parsed = [re.match(r'^\s*(-?1)\s+"?([^"]+?)"?\s*$', ln) for ln in raw if ln.strip()]
    bad = sum(1 for m in parsed if m is None)
    L = pd.DataFrame([(int(m.group(1)), m.group(2)) for m in parsed if m], columns=["label", "ts"])
    L["measured_at"] = pd.to_datetime(L["ts"], format="%d/%m/%Y %H:%M:%S", errors="coerce")
    miss_rate = X.isna().mean()
    const = (X.nunique(dropna=True) <= 1)
    labels = L["label"].value_counts()

    lines += [
        "- **결과: 로드 성공**",
        "",
        "### 2-1. 파일 구조",
        "",
        md_table(["파일", "행", "열", "비고"], [
            ["secom.data", f"{X.shape[0]:,}", f"{X.shape[1]:,}", "공백 구분, 결측은 NaN"],
            ["secom_labels.data", f"{L.shape[0]:,}", "2 (라벨, 시각)", "라벨 -1=Pass, 1=Fail"],
        ]),
        "",
        f"- 두 파일 행 수 일치: **{'예' if len(X) == len(L) else '아니오 — 정렬 확인 필요'}** (같은 순서의 행이 같은 샘플)",
        f"- 형식이 다른 라벨 줄: {bad:,}건 · 시각 변환 실패: {L['measured_at'].isna().sum():,}건 · 기간 {L['measured_at'].min()} ~ {L['measured_at'].max()}",
        f"- 시각 순서 정렬 여부: {'시간순' if L['measured_at'].is_monotonic_increasing else '시간순 아님 → SPC 그릴 때 정렬 필요'}",
        "",
        "### 2-2. 라벨",
        "",
        md_table(["라벨", "샘플 수"], [[f"`{k}`" + (" (Fail)" if k == 1 else " (Pass)" if k == -1 else ""), f"{v:,}"] for k, v in labels.items()]),
        "",
        f"- Pass : Fail ≈ {labels.get(-1, 0) / max(labels.get(1, 1), 1):.1f} : 1 (불균형)",
        "",
        "### 2-3. 결측·무의미 변수",
        "",
        f"- 전체 결측 셀: {int(X.isna().sum().sum()):,}개 ({X.isna().mean().mean():.1%})",
        f"- 결측률 50% 초과 변수: {int((miss_rate > 0.5).sum())}개",
        f"- 값이 하나뿐인(분산 0) 변수: {int(const.sum())}개",
        f"- 두 조건을 빼고 남는 변수: {int((~(miss_rate > 0.5) & ~const).sum())}개 → ProcessVariable 후보",
        "",
        "### 2-4. 주의 사항",
        "",
        "- 590개 변수의 실제 의미(장비·센서 이름)는 **익명화**되어 있다. 변수에 임의로 공정 이름을 붙이지 않는다.",
        "- SECOM은 WM-811K와 출처가 다르므로 웨이퍼·로트와 연결하지 않는다.",
    ]
    print(write_section(KEY, "\n".join(lines)))
    print("완료 → docs/data-check.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
