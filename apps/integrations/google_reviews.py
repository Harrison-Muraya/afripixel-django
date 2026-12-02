"""Google Places review fetch, local JSON merge, cache, and admin diagnostics."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from django.conf import settings

_CACHE = {"expires": 0.0, "api_reviews": [], "listing_uri": "", "initialized": False, "last_error": "", "last_fetched_at": None}


def safe_external_url(value, require_https=False):
    value = str(value or "").strip()
    parsed = urllib.parse.urlparse(value)
    allowed = {"https"} if require_https else {"http", "https"}
    return value if parsed.scheme in allowed and parsed.netloc and not parsed.username and not parsed.password else ""

def _config():
    api_key = os.getenv("GOOGLE_PLACES_API_KEY", "").strip()
    place_id = os.getenv("GOOGLE_PLACE_ID", "").strip()
    if place_id.startswith("places/"):
        place_id = place_id[len("places/"):]
    return api_key, place_id


def _json_path():
    override = os.getenv("GOOGLE_REVIEWS_JSON", "").strip()
    path = Path(override) if override else Path(settings.BASE_DIR) / "data" / "google_reviews.json"
    if override and not path.is_absolute():
        path = Path(settings.BASE_DIR) / path
    return path


def _normalize(row):
    if not isinstance(row, dict):
        return None
    text = str(row.get("text") or row.get("review") or "").strip()
    if not text:
        return None
    try:
        rating = float(row.get("rating") or row.get("stars") or 5)
    except (TypeError, ValueError):
        rating = 5.0
    rating = min(5.0, max(1.0, rating or 5.0))
    photo = str(row.get("author_photo") or row.get("photo") or "").strip()
    if not photo.startswith("https://"):
        photo = ""
    return {
        "text": text, "rating": rating, "stars": min(5, max(1, round(rating + 1e-6))),
        "author": str(row.get("author") or row.get("name") or "Google reviewer").strip() or "Google reviewer",
        "author_photo": photo,
        "relative_time": str(row.get("relative_time") or row.get("time") or "").strip(),
        "review_maps_uri": safe_external_url(row.get("review_maps_uri") or row.get("maps_uri") or row.get("url") or ""),
    }


def _json_reviews():
    try:
        data = json.loads(_json_path().read_text(encoding="utf-8"))
        rows = data.get("reviews", []) if isinstance(data, dict) else data
        return [item for item in (_normalize(row) for row in rows if isinstance(rows, list)) if item]
    except (OSError, ValueError, TypeError):
        return []


def _config_ok(api_key, place_id):
    bad = {"your_server_key", "your_place_id", "chij..."}
    return bool(api_key and place_id and api_key.lower() not in bad and "your_place" not in place_id.lower() and not place_id.endswith("..."))


def _fetch(api_key, place_id):
    url = "https://places.googleapis.com/v1/places/" + urllib.parse.quote(place_id, safe="")
    request = urllib.request.Request(url, headers={"X-Goog-Api-Key": api_key, "X-Goog-FieldMask": "reviews,googleMapsUri,rating,userRatingCount", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=12) as response:
        data = json.loads(response.read().decode("utf-8", errors="replace"))
    reviews = []
    for row in data.get("reviews", []):
        text = row.get("text") or row.get("originalText") or {}
        author = row.get("authorAttribution") or {}
        normalized = _normalize({
            "text": text.get("text", "") if isinstance(text, dict) else "",
            "rating": row.get("rating"), "author": author.get("displayName"),
            "author_photo": author.get("photoUri"),
            "relative_time": row.get("relativePublishTimeDescription"),
            "review_maps_uri": row.get("googleMapsUri"),
        })
        if normalized:
            reviews.append(normalized)
    return reviews, str(data.get("googleMapsUri") or "").strip()


def _merge(api_reviews, json_reviews):
    out, seen = [], set()
    for row in list(api_reviews or []) + list(json_reviews or []):
        key = f"{row.get('author','').strip().lower()}|{row.get('text','').strip().lower()[:100]}"
        if key not in seen:
            seen.add(key)
            out.append(row)
    try:
        limit = max(0, int(os.getenv("GOOGLE_REVIEWS_MAX_DISPLAY", "0")))
    except ValueError:
        limit = 0
    return out[:limit] if limit else out


def clear_cache():
    _CACHE.update({"expires": 0.0, "initialized": False})


def get_reviews(refresh=False):
    api_key, place_id = _config()
    local = _json_reviews()
    business_url = safe_external_url(os.getenv("GOOGLE_BUSINESS_REVIEWS_URL", ""))
    embed_url = safe_external_url(os.getenv("GOOGLE_REVIEWS_EMBED_SRC", ""), require_https=True)
    listing = business_url
    if not _config_ok(api_key, place_id):
        return _merge([], local), listing
    now = time.monotonic()
    if refresh:
        clear_cache()
    if _CACHE["initialized"] and now < _CACHE["expires"]:
        return _merge(_CACHE["api_reviews"], local), _CACHE["listing_uri"] or listing
    try:
        reviews, listing = _fetch(api_key, place_id)
        _CACHE.update({"api_reviews": reviews, "listing_uri": listing or business_url, "expires": now + max(120, min(86400, int(os.getenv("GOOGLE_PLACES_REVIEWS_CACHE_SECONDS", "3600")))), "initialized": True, "last_error": "", "last_fetched_at": datetime.now(timezone.utc)})
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError, KeyError) as exc:
        _CACHE.update({"initialized": True, "expires": now + 300, "last_error": str(exc)})
        if local:
            return _merge([], local), business_url
    return _merge(_CACHE.get("api_reviews", []), local), _CACHE.get("listing_uri") or listing


def debug_status(refresh=False):
    api_key, place_id = _config()
    if refresh:
        clear_cache()
    reviews, listing = get_reviews(refresh=refresh)
    now = time.monotonic()
    active = _CACHE["initialized"] and now < _CACHE["expires"]
    try:
        max_display = max(0, int(os.getenv("GOOGLE_REVIEWS_MAX_DISPLAY", "0"))) or "unlimited"
    except ValueError:
        max_display = "unlimited"
    try:
        cache_seconds = max(120, min(86400, int(os.getenv("GOOGLE_PLACES_REVIEWS_CACHE_SECONDS", "3600"))))
    except ValueError:
        cache_seconds = 3600
    embed = os.getenv("GOOGLE_REVIEWS_EMBED_SRC", "")
    business = safe_external_url(os.getenv("GOOGLE_BUSINESS_REVIEWS_URL", ""))
    return {
        "api_key_set": bool(api_key), "api_key_configured": _config_ok(api_key, place_id),
        "place_id_set": bool(place_id), "place_id_preview": (place_id[:8] + "…" + place_id[-4:]) if len(place_id) > 16 else (place_id or "—"),
        "embed_src_set": bool(embed), "business_url_set": bool(business), "cache_seconds": cache_seconds,
        "cache_active": active, "cache_expires_in_sec": int(_CACHE["expires"] - now) if active else 0,
        "review_count": len(reviews), "maps_listing_uri": listing, "last_error": _CACHE["last_error"],
        "reviews_preview": [{"author": row["author"], "stars": row["stars"], "snippet": row["text"][:120]} for row in reviews[:12]],
        "using_placeholder_reviews": not reviews and (not _config_ok(api_key, place_id) or bool(_CACHE["last_error"])),
        "api_review_count": len(_CACHE["api_reviews"]), "json_review_count": len(_json_reviews()),
        "max_display": max_display, "json_path": str(_json_path()),
        "last_fetched_at": _CACHE["last_fetched_at"].isoformat() if _CACHE["last_fetched_at"] else "",
    }


