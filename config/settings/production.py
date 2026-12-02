from .base import *  # noqa: F403

DEBUG = False
if not SECRET_KEY or SECRET_KEY.lower().startswith(("replace-with", "dev-only")):
    raise RuntimeError("Set a unique SECRET_KEY in production.")
if not SITE_URL.startswith("https://"):
    raise RuntimeError("Set SITE_URL to the production HTTPS origin.")
if not os.getenv("ALLOWED_HOSTS"):
    raise RuntimeError("Set ALLOWED_HOSTS for the production site.")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "true").lower() in {"1", "true", "yes"}
