import base64
from io import BytesIO

from PIL import Image
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from fab.models import FailureType, ProcessStep

from .models import User


class ProfileSerializer(serializers.ModelSerializer):
    avatar_image = serializers.CharField(max_length=400_000, required=False, allow_blank=True)

    def validate_avatar_image(self, value):
        if not value:
            return ""
        prefix = "data:image/png;base64,"
        if not value.startswith(prefix):
            raise serializers.ValidationError("지원하지 않는 프로필 사진 형식입니다.")
        try:
            raw = base64.b64decode(value[len(prefix):], validate=True)
            with Image.open(BytesIO(raw), formats=["PNG"]) as image:
                if image.size != (256, 256) or image.is_animated:
                    raise ValueError
                thumbnail = image.convert("RGBA")
                thumbnail.info.clear()
                output = BytesIO()
                thumbnail.save(output, format="PNG")
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
            raise serializers.ValidationError("프로필 사진을 읽을 수 없습니다.") from exc
        return prefix + base64.b64encode(output.getvalue()).decode("ascii")

    interest_patterns = serializers.ListField(
        child=serializers.ChoiceField(choices=FailureType.values),
        required=False, max_length=len(FailureType.values),
    )

    def validate_interest_patterns(self, values):
        return list(dict.fromkeys(values))

    interest_steps = serializers.PrimaryKeyRelatedField(
        many=True, queryset=ProcessStep.objects.all(), required=False
    )

    class Meta:
        model = User
        fields = ("id", "username", "nickname", "bio", "interest_steps", "avatar", "avatar_image",
                  "affiliation_type", "affiliation", "role", "experience", "interest_patterns",
                  "show_affiliation", "show_experience", "show_interests")
        read_only_fields = ("id", "username")

    @transaction.atomic
    def update(self, instance, validated_data):
        return super().update(instance, validated_data)


class SignupSerializer(ProfileSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta(ProfileSerializer.Meta):
        fields = (*ProfileSerializer.Meta.fields, "password")
        read_only_fields = ("id",)

    def validate(self, attrs):
        candidate = User(username=attrs["username"], nickname=attrs.get("nickname", ""))
        try:
            password_validation.validate_password(attrs["password"], user=candidate)
        except ValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        steps = validated_data.pop("interest_steps", [])
        try:
            with transaction.atomic():
                user = User.objects.create_user(**validated_data)
                user.interest_steps.set(steps)
        except IntegrityError as exc:
            username = User.normalize_username(validated_data["username"])
            if User.objects.filter(username=username).exists():
                raise serializers.ValidationError(
                    {"username": "이미 사용 중인 아이디입니다."}
                ) from exc
            raise
        return user


class PublicProfileSerializer(serializers.ModelSerializer):
    report_count = serializers.IntegerField(source="case_reports.count", read_only=True)
    received_likes = serializers.SerializerMethodField()

    def get_received_likes(self, obj):
        return obj.case_reports.filter(like_users__isnull=False).count()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.show_affiliation:
            data["affiliation"] = instance.affiliation
        if instance.show_experience:
            data["experience"] = instance.experience
        if instance.show_interests:
            data["interest_step_names"] = list(instance.interest_steps.values_list("name", flat=True))
            data["interest_patterns"] = instance.interest_patterns
        return data

    follower_count = serializers.IntegerField(source="followers.count", read_only=True)
    following_count = serializers.IntegerField(source="followings.count", read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "nickname", "bio", "follower_count", "following_count",
                  "avatar", "avatar_image", "affiliation_type", "role", "report_count", "received_likes")


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate_refresh(self, value):
        try:
            token = RefreshToken(value)
        except TokenError as exc:
            raise InvalidToken("유효한 refresh 토큰이 필요합니다.") from exc
        user = self.context["request"].user
        if str(token.payload.get(api_settings.USER_ID_CLAIM)) != str(
            getattr(user, api_settings.USER_ID_FIELD)
        ):
            raise PermissionDenied("본인의 refresh 토큰만 폐기할 수 있습니다.")
        return token
