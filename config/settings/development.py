from .base import *  # noqa: F403

if not SECRET_KEY:
    SECRET_KEY = "dev-only-key-never-use-in-production"

DEBUG = os.getenv("DEBUG", "true").lower() in {"1", "true", "yes", "on"}
if DEBUG:
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
