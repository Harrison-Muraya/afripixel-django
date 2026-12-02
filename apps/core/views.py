"""Operational endpoints retained from the Flask application."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import escape

from apps.core.db import legacy_database_exists


def robots_txt(request):
    sitemap = request.build_absolute_uri(reverse("sitemap_xml"))
    return HttpResponse(f"User-agent: *\nDisallow: /admin/\nAllow: /\n\nSitemap: {sitemap}\n", content_type="text/plain")


def _noindex_paths():
    if not legacy_database_exists():
        return set()
    try:
        from apps.website.models import PageSeo
        return {path.rstrip("/") or "/" for path in PageSeo.objects.filter(noindex=True).values_list("path", flat=True)}
    except Exception:
        return set()


def sitemap_xml(request):
    names = ["index", "services", "website_development", "real_estate", "virtual_tours", "digital_marketing", "content_creation", "success_stories", "our_works", "ecommerce_websites", "corporate_websites", "custom_systems", "about", "contact", "blog_index"]
    noindex = _noindex_paths()
    urls = [request.build_absolute_uri(reverse(name)) for name in names]
    data_root = Path(settings.BASE_DIR) / "data"
    for filename, collection in (("case_studies.json", "studies"), ("custom_systems.json", "systems")):
        try:
            data = json.loads((data_root / filename).read_text(encoding="utf-8"))
            for item in data.get(collection, []):
                slug = item.get("slug")
                if slug:
                    route = "case_study_detail" if collection == "studies" else "custom_system_detail"
                    urls.append(request.build_absolute_uri(reverse(route, kwargs={"slug": slug})))
        except (OSError, ValueError, TypeError):
            continue
    if legacy_database_exists():
        try:
            from apps.blog.models import BlogPost
            slugs = BlogPost.objects.filter(status="published").values_list("slug", flat=True)
            urls.extend(request.build_absolute_uri(reverse("blog_post", kwargs={"slug": slug})) for slug in slugs)
        except Exception:
            pass

    filtered = []
    for url in urls:
        path = urllib.parse.urlparse(url).path.rstrip("/") or "/"
        prefix = settings.SITE_BASE_PATH.rstrip("/")
        if prefix and (path == prefix or path.startswith(prefix + "/")):
            path = path[len(prefix):] or "/"
        if path not in noindex:
            filtered.append(url)
    body = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{escape(url)}</loc></url>" for url in filtered) + "</urlset>"
    return HttpResponse(body, content_type="application/xml")


def favicon(request):
    candidates = [
        Path(settings.BASE_DIR) / "afripixel.ico",
        Path(settings.BASE_DIR) / "static" / "img" / "favicons" / "afripixel.ico",
        Path(settings.BASE_DIR) / "static" / "favicon.ico",
    ]
    path = next((candidate for candidate in candidates if candidate.is_file()), None)
    if path is None:
        raise Http404
    return HttpResponse(path.read_bytes(), content_type="image/x-icon")


def preview_afripixel_flow(request, subpath=""):
    """Fixed-origin proxy preserving the Flask same-origin iframe preview."""
    host = "https://afripixelflow.co.ke"
    upstream = host + "/" + (subpath or "").lstrip("/")
    if request.META.get("QUERY_STRING"):
        upstream += "?" + request.META["QUERY_STRING"]
    req = urllib.request.Request(upstream, headers={"User-Agent": request.headers.get("User-Agent", "AfriPixelPreview/1.0"),
                                                      "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            content_type = response.headers.get("Content-Type", "text/html; charset=utf-8")
            match = re.search(r"charset=([^;]+)", content_type, re.I)
            body = response.read().decode(match.group(1).strip() if match else "utf-8", errors="replace")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError):
        return HttpResponse("Preview is temporarily unavailable.", status=502, content_type="text/plain")
    if not re.search(r"<base\s", body, re.I):
        body = re.sub(r"(<head[^>]*>)", rf'\1<base href="{host}/">', body, count=1, flags=re.I)

    def rewrite(match):
        quote, url = match.group(1), match.group(2)
        parsed = urllib.parse.urlparse(url)
        if parsed.netloc and parsed.netloc.lower() not in {"afripixelflow.co.ke", "www.afripixelflow.co.ke"}:
            return match.group(0)
        proxied = settings.SITE_BASE_PATH.rstrip("/") + "/preview/afripixel-flow/" + parsed.path.lstrip("/")
        if parsed.query:
            proxied += "?" + parsed.query
        if parsed.fragment:
            proxied += "#" + parsed.fragment
        return f"href={quote}{proxied}{quote}"

    body = re.sub(r'href=(["\'])(https?://(?:www\.)?afripixelflow\.co\.ke[^"\']*)\1', rewrite, body, flags=re.I)
    response = HttpResponse(body, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "public, max-age=120"
    response.headers.pop("X-Frame-Options", None)
    return response


def legacy_routes_listing(request):
    return redirect("index", permanent=True)