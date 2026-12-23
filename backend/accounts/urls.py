from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (FollowView, LogoutView, MeView, ProfileOptionsView, PublicProfileView,
                    SavedReportsView, SavedWafersView, SignupView, UserReportsView)

urlpatterns = [
    path("accounts/profile-options/", ProfileOptionsView.as_view(), name="profile_options"),
    path("accounts/me/bookmarks/wafers/", SavedWafersView.as_view(), name="saved_wafers"),
    path("accounts/me/bookmarks/reports/", SavedReportsView.as_view(), name="saved_reports"),
    path("users/<str:username>/reports/", UserReportsView.as_view(), name="user_reports"),
    path("accounts/signup/", SignupView.as_view(), name="signup"),
    path("accounts/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("accounts/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("accounts/logout/", LogoutView.as_view(), name="token_blacklist"),
    path("accounts/me/", MeView.as_view(), name="me"),
    path("users/<str:username>/", PublicProfileView.as_view(), name="public_profile"),
    path("users/<str:username>/follow/", FollowView.as_view(), name="follow"),
]
