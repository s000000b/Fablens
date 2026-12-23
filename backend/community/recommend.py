"""사례 글 추천 (WBS 2.8 나머지 — FR-10 맞춤 사례, FR-11 관련 사례).

기획서 3.4의 점수식을 그대로 쓴다. 모든 점수는 0~1 사이 값의 가중합이다.

맞춤 추천 (로그인 사용자)
    score = 0.4 × 관심 공정 일치
          + 0.3 × 내가 좋아요·북마크한 글 중 같은 패턴의 비율
          + 0.2 × 지금 보고 있는 웨이퍼·글과 같은 패턴
          + 0.1 × 인기도 (log(1+좋아요) / log(1+최대 좋아요))
    - 내가 쓴 글, 이미 좋아요한 글은 제외한다.
    - 비로그인 사용자는 '지금 보는 웨이퍼와 같은 패턴' + 인기도만 쓴다.

관련 사례 (사례 상세 하단)
    score = 0.6 × 같은 패턴 + 0.3 × 같은 공정 + 0.1 × 인기도   (자기 자신 제외)

점수와 함께 '왜 추천됐는지(reasons)'를 돌려준다 → 화면에 근거로 표시할 수 있다.
"""
from __future__ import annotations

import math
from collections import Counter

from django.db.models import Count

from .models import CaseReport


def _candidates():
    return (CaseReport.objects.select_related("author", "process_step")
            .annotate(like_count=Count("like_users", distinct=True),
                      comment_count=Count("comments", distinct=True)))


def _popularity(like_count: int, max_likes: int) -> float:
    return math.log1p(like_count) / math.log1p(max_likes) if max_likes > 0 else 0.0


def personalized(user=None, context_type: str | None = None, limit: int = 6):
    """[(report, score, reasons)] 점수 높은 순."""
    reports = list(_candidates())
    if not reports:
        return []
    max_likes = max(r.like_count for r in reports)

    steps, pattern_share, exclude = set(), {}, set()
    logged_in = bool(user and user.is_authenticated)
    if logged_in:
        steps = set(user.interest_steps.values_list("id", flat=True))
        liked = set(user.liked_reports.values_list("id", flat=True))
        bookmarked = set(user.bookmarked_reports.values_list("id", flat=True))
        history = CaseReport.objects.filter(id__in=liked | bookmarked).values_list("failure_type", flat=True)
        cnt = Counter(t for t in history if t)
        total = sum(cnt.values())
        pattern_share = {t: c / total for t, c in cnt.items()} if total else {}
        exclude = liked | set(CaseReport.objects.filter(author=user).values_list("id", flat=True))

    results = []
    for r in reports:
        if r.id in exclude:
            continue
        reasons, score = [], 0.0
        if logged_in and r.process_step_id and r.process_step_id in steps:
            score += 0.4
            reasons.append(f"관심 공정({r.process_step.name}) 일치")
        share = pattern_share.get(r.failure_type, 0.0)
        if share:
            score += 0.3 * share
            reasons.append(f"좋아요·북마크한 글의 {share:.0%}가 같은 패턴")
        if context_type and r.failure_type == context_type:
            score += 0.2
            reasons.append(f"보고 있는 웨이퍼와 같은 패턴({context_type})")
        pop = _popularity(r.like_count, max_likes)
        if pop:
            score += 0.1 * pop
            reasons.append(f"좋아요 {r.like_count}개")
        results.append((r, round(score, 4), reasons or ["최근 글"]))

    results.sort(key=lambda x: (-x[1], -x[0].created_at.timestamp(), -x[0].id))
    return results[:limit]


def related(report: CaseReport, limit: int = 5):
    reports = [r for r in _candidates() if r.id != report.id]
    if not reports:
        return []
    max_likes = max(r.like_count for r in reports)
    results = []
    for r in reports:
        reasons, score = [], 0.0
        if report.failure_type and r.failure_type == report.failure_type:
            score += 0.6
            reasons.append(f"같은 패턴({r.failure_type})")
        if report.process_step_id and r.process_step_id == report.process_step_id:
            score += 0.3
            reasons.append(f"같은 공정({r.process_step.name})")
        pop = _popularity(r.like_count, max_likes)
        if pop:
            score += 0.1 * pop
            reasons.append(f"좋아요 {r.like_count}개")
        if score > 0:  # 아무 공통점 없는 글은 '관련'으로 보여 주지 않음
            results.append((r, round(score, 4), reasons))
    results.sort(key=lambda x: (-x[1], -x[0].created_at.timestamp(), -x[0].id))
    return results[:limit]
