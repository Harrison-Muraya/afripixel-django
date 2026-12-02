"""301 redirects retained from the Flask app's JSON and database rules."""
import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse
from django.conf import settings
from django.db.utils import DatabaseError
from django.http import HttpResponsePermanentRedirect
from apps.core.db import legacy_database_exists


@lru_cache(maxsize=1)
def _file_redirects():
    try:
        data = json.loads((Path(settings.BASE_DIR) / "data" / "legacy_redirects.json").read_text(encoding="utf-8"))
        redirects = data.get("redirects", {}) if isinstance(data, dict) else {}
        return {str(path).rstrip("/") or "/": str(target).strip() for path, target in redirects.items() if isinstance(target, str)}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _safe_target(target):
    parsed = urlparse(target)
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        prefix = settings.SITE_BASE_PATH.rstrip("/")
        if prefix and target != prefix and not target.startswith(prefix + "/"):
            return prefix + (target if target.startswith("/") else "/" + target)
        if prefix and target == "/":
            return prefix + "/"
        return target
    if parsed.scheme in {"http", "https"} and parsed.netloc and not parsed.username and not parsed.password:
        return target
    return ""


class LegacyRedirectMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in {"GET", "HEAD"}:
            path = request.path_info.rstrip("/") or "/"
            target = ""
            if path.startswith("/work/success-stories/"):
                target = "/our-works"
            if legacy_database_exists():
                try:
                    from apps.website.models import LegacyRedirect
                    row = LegacyRedirect.objects.filter(from_path=path, is_active=True).first()
                    if row:
                        target = row.to_path
                except DatabaseError:
                    pass
            target = _safe_target(target) or _safe_target(_file_redirects().get(path, ""))
            if target:
                return HttpResponsePermanentRedirect(target)
        return self.get_response(request)
