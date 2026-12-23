"""유사 웨이퍼 추천 (FR-09).

웨이퍼마다 저장된 41차원 특징 벡터(5링 × 8섹터 불량 밀도 + 전체 불량률)의
코사인 유사도가 높은 웨이퍼를 추천한다. 불량이 '어디에' 몰려 있는지가 비슷하면
같은 원인일 가능성이 높다는 가정이다 (기획서 3.4).

웨이퍼 1,000장 × 41차원이라 요청마다 계산해도 빠르지만, 벡터 행렬은 캐시에 둔다.
"""
from __future__ import annotations

import numpy as np
from django.core.cache import cache

from .models import Wafer

CACHE_KEY = "fab:feature_matrix"
CACHE_SECONDS = 60 * 60


def _matrix():
    """(웨이퍼 id 배열, 정규화된 특징 행렬). 웨이퍼 수가 바뀌면 다시 만든다."""
    count = Wafer.objects.count()
    cached = cache.get(CACHE_KEY)
    if cached and cached[0] == count:
        return cached[1], cached[2]
    rows = list(Wafer.objects.order_by("id").values_list("id", "feature_vector"))
    ids = np.array([r[0] for r in rows], dtype=np.int64)
    m = np.array([r[1] if r[1] else [0.0] * 41 for r in rows], dtype=np.float64)
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    m = np.divide(m, norms, out=np.zeros_like(m), where=norms > 0)
    cache.set(CACHE_KEY, (count, ids, m), CACHE_SECONDS)
    return ids, m


def similar_wafers(wafer_id: int, k: int = 6) -> list[tuple[int, float]]:
    """[(웨이퍼 id, 유사도 0~1)] 를 유사도 높은 순으로 k 개. 자기 자신은 제외."""
    ids, m = _matrix()
    pos = np.flatnonzero(ids == wafer_id)
    if not len(pos):
        return []
    sims = m @ m[pos[0]]
    sims[pos[0]] = -np.inf
    k = max(1, min(k, len(ids) - 1))
    top = np.argpartition(-sims, k - 1)[:k]
    top = top[np.argsort(-sims[top])]
    return [(int(ids[i]), round(float(sims[i]), 4)) for i in top]


def precision_at_k(k: int = 6) -> dict:
    """추천 Top-k 중 같은 패턴 비율(Precision@k)을 패턴별로 계산 — 발표 근거용."""
    ids, m = _matrix()
    types = dict(Wafer.objects.values_list("id", "failure_type"))
    t = np.array([types[i] for i in ids])
    sims = m @ m.T
    np.fill_diagonal(sims, -np.inf)
    top = np.argpartition(-sims, k - 1, axis=1)[:, :k]
    hit = (t[top] == t[:, None]).mean(axis=1)
    result = {p: round(float(hit[t == p].mean()), 3) for p in sorted(set(t))}
    result["_overall"] = round(float(hit.mean()), 3)
    # 비교 기준: 무작위로 골랐을 때 같은 패턴이 나올 확률
    result["_random_baseline"] = {p: round(float((t == p).mean()), 3) for p in sorted(set(t))}
    return result
