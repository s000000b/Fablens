from django.db.models import Count
from django.shortcuts import get_object_or_404
from community.serializers import CaseReportSummarySerializer
from fab.models import FailureType
from fab.serializers import WaferListSerializer
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .serializers import (
    LogoutSerializer,
    ProfileSerializer,
    PublicProfileSerializer,
    SignupSerializer,
)


class ProfileOptionsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        options = {
            key: [value for value, _ in User._meta.get_field(key).choices]
            for key in ("avatar", "affiliation_type", "role", "experience")
        }
        return Response({**options, "interest_patterns": FailureType.values})


class UserReportsView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CaseReportSummarySerializer

    def get_queryset(self):
        user = get_object_or_404(User, username=self.kwargs["username"], is_active=True)
        return user.case_reports.select_related("author").annotate(
            like_count=Count("like_users")).order_by("-created_at", "-id")


class SavedReportsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CaseReportSummarySerializer

    def get_queryset(self):
        return self.request.user.bookmarked_reports.select_related("author").annotate(
            like_count=Count("like_users")).order_by("-created_at", "-id")


class SavedWafersView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = WaferListSerializer

    def get_queryset(self):
        return self.request.user.bookmarked_wafers.select_related("lot").defer("feature_vector").order_by("id")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "with_map": True}


class SignupView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = SignupSerializer


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.validated_data["refresh"].blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class PublicProfileView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    queryset = User.objects.filter(is_active=True)
    serializer_class = PublicProfileSerializer
    lookup_field = "username"


class FollowView(APIView):
    permission_classes = [IsAuthenticated]

    def get_target(self, request, username):
        target = get_object_or_404(User, username=username, is_active=True)
        if target.pk == request.user.pk:
            raise serializers.ValidationError({"detail": "자기 자신을 팔로우할 수 없습니다."})
        return target

    def post(self, request, username):
        target = self.get_target(request, username)
        request.user.followings.add(target)
        return Response({"is_following": True}, status=status.HTTP_201_CREATED)

    def delete(self, request, username):
        target = self.get_target(request, username)
        request.user.followings.remove(target)
        return Response(status=status.HTTP_204_NO_CONTENT)
