"""
FabLens 백엔드 설정 (Django 5.2)

비밀 값은 이 파일에 쓰지 않고 backend/.env 에서 읽는다.
.env 는 .gitignore 에 들어 있고, 키 이름만 적은 .env.example 을 커밋한다.
"""
import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name, default=None, required=False):
    value = os.getenv(name, default)
    if required and not value:
        raise ImproperlyConfigured(f"backend/.env 에 {name} 값이 없습니다. .env.example 을 참고하세요.")
    return value


def env_list(name, default=""):
    return [v.strip() for v in env(name, default).split(",") if v.strip()]


# ---------------------------------------------------------------- 기본
SECRET_KEY = env("DJANGO_SECRET_KEY", required=True)
DEBUG = env("DJANGO_DEBUG", "True") == "True"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # 외부 라이브러리
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    # FabLens 앱
    "accounts",
    "fab",
    "analytics",
    "community",
    "ai_assist",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  # CommonMiddleware 보다 앞에 있어야 함
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# 최종 제출 시 데이터가 들어 있는 db.sqlite3 를 함께 제출한다 (강사님 안내)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# 커스텀 User — 반드시 첫 migrate 전에 설정 (docs/erd-review.md)
AUTH_USER_MODEL = "accounts.User"

# ---------------------------------------------------------------- DRF
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",  # 개발 중 브라우저(DRF 화면) 확인용
    ],
    # 기본: 조회는 누구나, 생성·수정·삭제는 로그인 사용자 (NFR-03)
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,  # 팀 합의 (docs/requirements.md 4장)
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    # AI API 에 ScopedRateThrottle(throttle_scope = "ai") 을 걸 때 쓰는 한도 (NFR-06)
    "DEFAULT_THROTTLE_RATES": {"ai": "30/day"},
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

# ---------------------------------------------------------------- CORS (Vue 개발 서버)
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

# ---------------------------------------------------------------- 외부 API (서버에서만 사용, NFR-02)
GMS_API_KEY = env("GMS_API_KEY", "")
GMS_BASE_URL = env("GMS_BASE_URL", "")
GMS_MODEL = env("GMS_MODEL", "")  # 키가 비어 있으면 AI 기능은 모의 응답

