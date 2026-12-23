from django.contrib import admin
from django.urls import include, path

# Base URL: /api/v1 (docs/api-spec.md)
urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("accounts.urls")),  # WBS 2.4 — 회원가입·JWT·프로필·팔로우
    path("api/v1/", include("fab.urls")),  # WBS 2.5 — 공정 단계·로트·웨이퍼·대시보드
    path("api/v1/", include("community.urls")),  # WBS 2.6 — 사례·댓글·좋아요·북마크
    path("api/v1/", include("community.recommend_urls")),  # WBS 2.8 case recommend
    path("api/v1/", include("analytics.urls")),  # WBS 2.7 — SECOM 변수·SPC
    path("api/v1/", include("ai_assist.urls")),  # WBS 2.9 — AI 원인 가설·작성 보조
]

