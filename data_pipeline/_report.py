"""docs/data-check.md 의 섹션을 갱신하는 공통 도구."""
from __future__ import annotations

import datetime as _dt
import platform
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
REPORT = REPO_ROOT / "docs" / "data-check.md"

HEADER = """# 데이터 로드 사전 검증 (F-D103, F-D107)

> 이 문서는 `data_pipeline/check_wm811k.py`, `data_pipeline/check_secom.py`를 **실제로 실행한 결과**로 자동 작성된다.
> 숫자를 손으로 고치지 않는다. 다시 확인하려면 스크립트를 다시 실행한다.
> 원본 데이터(`data_pipeline/raw/`)는 저장소에 올리지 않는다 (`.gitignore`).

"""


def env_line() -> str:
    import numpy, pandas  # noqa: E401

    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    return (
        f"- 실행 시각: {now} · Python {platform.python_version()} · "
        f"pandas {pandas.__version__} · numpy {numpy.__version__} · {platform.system()}"
    )


def write_section(key: str, body: str, report: Path | None = None, header: str | None = None) -> Path:
    """<!-- key:start --> ~ <!-- key:end --> 구간을 body로 바꾼다. 없으면 끝에 추가."""
    REPORT_ = report or REPORT
    start, end = f"<!-- {key}:start -->", f"<!-- {key}:end -->"
    block = f"{start}\n{body.rstrip()}\n{end}\n"
    REPORT_.parent.mkdir(parents=True, exist_ok=True)
    text = REPORT_.read_text(encoding="utf-8") if REPORT_.exists() else (header or HEADER)
    if start in text and end in text:
        before = text[: text.index(start)]
        after = text[text.index(end) + len(end):].lstrip("\n")
        text = before + block + ("\n" + after if after else "")
    else:
        text = text.rstrip() + "\n\n" + block
    REPORT_.write_text(text, encoding="utf-8")
    return REPORT_


def md_table(headers: list[str], rows: list[list[object]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)
