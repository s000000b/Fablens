"""python manage.py evaluate_similarity [--k 6]

유사 웨이퍼 추천의 Precision@k 를 패턴별로 계산해 docs/recommend-eval.md 에 기록한다.
"""
import datetime as dt
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from fab.recommend import precision_at_k


class Command(BaseCommand):
    help = "유사 웨이퍼 추천 Precision@k 평가 → docs/recommend-eval.md"

    def add_arguments(self, parser):
        parser.add_argument("--k", type=int, default=6)

    def handle(self, *args, k, **opts):
        r = precision_at_k(k)
        base = r.pop("_random_baseline")
        overall = r.pop("_overall")
        rows = "\n".join(f"| `{p}` | {v:.1%} | {base[p]:.1%} |" for p, v in sorted(r.items(), key=lambda x: -x[1]))
        md = f"""# 유사 웨이퍼 추천 평가 (FR-09)

> `python manage.py evaluate_similarity --k {k}` 실행 결과로 자동 작성된다. 숫자를 손으로 고치지 않는다.

- 실행 시각: {dt.datetime.now():%Y-%m-%d %H:%M}
- 방법: DB의 모든 웨이퍼마다 추천 Top-{k}를 뽑고, 그중 **같은 불량 패턴**인 비율(Precision@{k})을 계산
- 특징: 41차원 (5개 링 × 8개 섹터 불량 밀도 + 전체 불량률), 코사인 유사도
- 전체 Precision@{k}: **{overall:.1%}**

| 패턴 | Precision@{k} | 무작위 추천 시 기대값 |
|---|---|---|
{rows}

- 무작위 기대값보다 높을수록, 위치 기반 특징이 불량 패턴을 구분하고 있다는 뜻이다.
- 패턴 라벨은 사람이 붙인 것이고, 추천은 라벨을 보지 않고 특징 벡터만으로 계산한다.
"""
        out = Path(settings.BASE_DIR).parent / "docs" / "recommend-eval.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        self.stdout.write(md)
        self.stdout.write(self.style.SUCCESS(f"저장 → {out}"))
