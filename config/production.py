"""Gunicorn behind the host's TLS-terminating nginx proxy."""
import os

from .settings import *  # noqa: F403

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
ALLOWED_HOSTS = [host.strip() for host in os.environ["DJANGO_ALLOWED_HOSTS"].split(",") if host.strip()]
PREVIEW_STATIC_FILES = False
PUBLIC_EDITION = True
WHITENOISE_ROOT = FRONTEND_DIST
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "lexicon.entrypoints.FrontendStaticMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
