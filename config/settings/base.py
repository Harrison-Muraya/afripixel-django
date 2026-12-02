"""Shared settings for the AfriPixel Django migration."""
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
_settings_module = os.getenv("DJANGO_SETTINGS_MODULE", "")
_env_filename = ".env.production" if _settings_module.endswith(".production") else ".env"
load_dotenv(BASE_DIR / _env_filename, override=False)
SECRET_KEY = os.getenv("SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = [host.strip() for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if host.strip()]
SITE_URL = (os.getenv("SITE_URL") or "").strip().rstrip("/")
SITE_BASE_PATH = (os.getenv("SITE_BASE_PATH") or "").strip().rstrip("/")
if SITE_BASE_PATH and not SITE_BASE_PATH.startswith("/"):
    SITE_BASE_PATH = "/" + SITE_BASE_PATH
FORCE_SCRIPT_NAME = SITE_BASE_PATH or None

INSTALLED_APPS = [
    "django.contrib.contenttypes", "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "apps.core.apps.CoreConfig", "apps.accounts.apps.AccountsConfig", "apps.website.apps.WebsiteConfig",
    "apps.leads.apps.LeadsConfig", "apps.blog.apps.BlogConfig", "apps.portfolio.apps.PortfolioConfig",
    "apps.notifications.apps.NotificationsConfig", "apps.integrations.apps.IntegrationsConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "apps.website.redirects.LegacyRedirectMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "apps.core.compat.FlaskRequestAdapter",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.jinja2.Jinja2", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"environment": "config.jinja2.environment", "context_processors": ["django.template.context_processors.request", "apps.core.context_processors.site_context"]}}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# A separate local DB is the default. Point DATABASE_URL at the existing Flask
# DB only after the legacy schema and backup/rollback procedure are reviewed.
_db_url = (os.getenv("DATABASE_URL") or "").strip()
if _db_url:
    parsed = urlparse(_db_url)
    if parsed.scheme.startswith("sqlite"):
        db_path = unquote(parsed.path)
        if db_path in ("", "/:memory:"):
            db_path = ":memory:"
        elif db_path.startswith("/") and os.name == "nt" and len(db_path) > 3 and db_path[2] == ":":
            db_path = db_path[1:]
        DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": db_path}}
    elif parsed.scheme.startswith("mysql"):
        DATABASES = {"default": {"ENGINE": "django.db.backends.mysql", "NAME": unquote(parsed.path.lstrip("/")),
            "USER": unquote(parsed.username or ""), "PASSWORD": unquote(parsed.password or ""), "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or 3306), "OPTIONS": {"charset": "utf8mb4"}, "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60"))}}
    else:
        raise RuntimeError("DATABASE_URL must use sqlite or mysql")
elif os.getenv("DB_NAME") and os.getenv("DB_USER"):
    DATABASES = {"default": {"ENGINE": "django.db.backends.mysql", "NAME": os.environ["DB_NAME"], "USER": os.environ["DB_USER"],
        "PASSWORD": os.getenv("DB_PASSWORD", ""), "HOST": os.getenv("DB_HOST", "localhost"), "PORT": os.getenv("DB_PORT", "3306"),
        "OPTIONS": {"charset": "utf8mb4"}, "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60"))}}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = False
def _mount_url(value):
    parsed = urlparse(value)
    if parsed.scheme or not SITE_BASE_PATH:
        return value
    path = value if value.startswith("/") else "/" + value
    if path != SITE_BASE_PATH and not path.startswith(SITE_BASE_PATH + "/"):
        path = SITE_BASE_PATH + path
    return path.rstrip("/") + ("/" if value.endswith("/") else "")


STATIC_URL = _mount_url(os.getenv("STATIC_URL", "/assets/"))
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = _mount_url(os.getenv("MEDIA_URL", "/media/"))
MEDIA_ROOT = BASE_DIR / "media"
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() in {"1", "true", "yes"}
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "true").lower() in {"1", "true", "yes"}
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
DEFAULT_FROM_EMAIL = os.getenv("MAIL_FROM", os.getenv("SMTP_USERNAME", "emails@afripixelsolutions.com"))
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.getenv("SMTP_HOST", "mail.afripixelsolutions.com")
EMAIL_PORT = int(os.getenv("SMTP_PORT", "587"))
EMAIL_HOST_USER = os.getenv("SMTP_USERNAME", "emails@afripixelsolutions.com")
EMAIL_HOST_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes", "on"}
EMAIL_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() in {"1", "true", "yes", "on"}
EMAIL_TIMEOUT = int(os.getenv("SMTP_TIMEOUT", "20"))
# The local cache supports authentication throttles. Use shared cache storage
# when deploying multiple workers or hosts.
CACHES = {"default": {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": os.getenv("DJANGO_CACHE_LOCATION", "afripixel-django-auth"),
}}


MAIL_TO = os.getenv("MAIL_TO", "support@afripixelsolutions.com")
MAIL_CC = os.getenv("MAIL_CC", "jane@afripixelsolutions.com")
TINYMCE_API_KEY = os.getenv("TINYMCE_API_KEY", "")

