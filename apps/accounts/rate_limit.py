"""Small cache-backed throttles for public admin authentication endpoints.

Keys contain only an HMAC of the client address and normalized identity, never
raw usernames, emails, tokens, or IP addresses.
"""
import hashlib
import hmac
import os

from django.conf import settings
from django.core.cache import cache
from django.utils.encoding import force_bytes

WINDOW_SECONDS = 15 * 60
LOGIN_MAX_FAILURES = max(3, int(os.getenv("ADMIN_LOGIN_MAX_FAILURES", "10")))
RESET_REQUEST_MAX_FAILURES = max(2, int(os.getenv("ADMIN_RESET_REQUEST_MAX_FAILURES", "5")))
RESET_TOKEN_MAX_FAILURES = max(3, int(os.getenv("ADMIN_RESET_TOKEN_MAX_FAILURES", "10")))


def _key(scope, request, identity=""):
    address = request.META.get("REMOTE_ADDR", "unknown")
    material = f"{address}|{str(identity or '').strip().casefold()}".encode("utf-8", errors="replace")
    digest = hmac.new(force_bytes(settings.SECRET_KEY), material, hashlib.sha256).hexdigest()
    return f"afripixel:auth-throttle:{scope}:{digest}"


def is_limited(scope, request, identity="", threshold=LOGIN_MAX_FAILURES):
    try:
        return int(cache.get(_key(scope, request, identity), 0) or 0) >= threshold
    except Exception:
        # A cache outage must not make sign-in or reset unavailable.
        return False


def record_failure(scope, request, identity=""):
    key = _key(scope, request, identity)
    try:
        if not cache.add(key, 1, timeout=WINDOW_SECONDS):
            try:
                cache.incr(key)
            except ValueError:
                cache.add(key, 1, timeout=WINDOW_SECONDS)
    except Exception:
        pass


def clear_failures(scope, request, identity=""):
    try:
        cache.delete(_key(scope, request, identity))
    except Exception:
        pass