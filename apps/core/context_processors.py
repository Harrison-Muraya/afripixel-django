"""Shared template data and SEO metadata for the retained Jinja pages."""
import json
import os
from datetime import timezone
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

from apps.core.db import legacy_database_exists


def _json(name, default):
    try:
        return json.loads((Path(settings.BASE_DIR) / "data" / name).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def _absolute_url(request, value):
    raw = str(value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return raw
    if raw.startswith("//"):
        return ""
    if raw.startswith("/"):
        path = raw
    elif raw.startswith(("static/", "media/")):
        path = "/" + raw
    else:
        static_root = settings.STATIC_URL.rstrip("/")
        if urlparse(static_root).scheme:
            path = static_root + "/" + raw.lstrip("/")
        else:
            path = static_root + "/" + raw.lstrip("/")
    prefix = getattr(settings, "SITE_BASE_PATH", "").rstrip("/")
    public_path = path if prefix and (path == prefix or path.startswith(prefix + "/")) else prefix + path
    return (settings.SITE_URL.rstrip("/") + public_path) if settings.SITE_URL else request.build_absolute_uri(public_path)


def _media_url(request, value):
    raw = str(value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        if "/static/" in parsed.path:
            return _absolute_url(request, parsed.path.split("/static/", 1)[-1].lstrip("/"))
        if "/assets/" in parsed.path:
            return _absolute_url(request, parsed.path.split("/assets/", 1)[-1].lstrip("/"))
        return raw
    if raw.startswith("/media/"):
        return _absolute_url(request, raw)
    if raw.startswith("/static/"):
        return _absolute_url(request, raw)
    if raw.startswith("/assets/"):
        return _absolute_url(request, raw[len("/assets/"):])
    relative = raw.lstrip("/")
    if (settings.MEDIA_ROOT / relative).is_file():
        return _absolute_url(request, settings.MEDIA_URL.rstrip("/") + "/" + relative)
    return _absolute_url(request, relative)


def _case_study_for_path(path, request):
    prefix = "/work/success-stories/"
    if not path.startswith(prefix):
        return None
    slug = path[len(prefix):].strip("/")
    data = _json("case_studies.json", {})
    studies = data.get("studies", []) if isinstance(data, dict) else []
    study = next((row for row in studies if isinstance(row, dict) and row.get("slug") == slug), None)
    if not study:
        return None
    study = dict(study)
    for kind in ("hero", "card"):
        image = study.get(f"{kind}_image_url") or study.get(f"{kind}_image") or ""
        if image and not str(image).startswith(("http://", "https://")):
            image = f"img/case-studies/{slug}/{str(image).lstrip('/')}"
        study[f"{kind}_image_abs"] = _media_url(request, image)
    return study


def _iso_datetime(value):
    if not value:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _schema_for_request(request, seo, study=None, post=None, default_image=""):
    endpoint = getattr(request, "endpoint", "") or ""
    if endpoint.startswith("admin") or endpoint in {"favicon", "robots_txt", "sitemap_xml", "legacy_routes_listing"}:
        return None

    origin = settings.SITE_URL.rstrip("/")
    def absolute(path):
        public_path = settings.SITE_BASE_PATH.rstrip("/") + path
        if path == "/":
            public_path = settings.SITE_BASE_PATH.rstrip("/")
            return origin + public_path if origin else request.build_absolute_uri(public_path or "/")
        return origin + public_path if origin else request.build_absolute_uri(public_path)

    business = os.getenv("SITE_BUSINESS_NAME", "AfriPixel Pinnacle Solutions").strip()
    phone = os.getenv("SITE_PHONE", "+254714893057").strip()
    description = (os.getenv("SITE_SCHEMA_DESCRIPTION") or
                   "Digital marketing, website development, virtual tours, and content creation in Kenya.").strip()
    reviews_url = os.getenv("GOOGLE_BUSINESS_REVIEWS_URL", "").strip()
    logo_url = default_image or absolute("/static/img/afripixel-logo.png")
    organization = {
        "@type": "Organization", "@id": absolute("/#organization"), "name": business,
        "alternateName": "AfriPixel", "url": absolute("/"),
        "logo": {"@type": "ImageObject", "url": logo_url},
        "email": settings.MAIL_TO, "description": description,
    }
    service = {
        "@type": "ProfessionalService", "@id": absolute("/#business"), "name": business,
        "url": absolute("/"), "image": logo_url, "description": description,
        "areaServed": {"@type": "Country", "name": "Kenya"},
        "address": {"@type": "PostalAddress", "addressCountry": "KE"},
    }
    if phone:
        organization["telephone"] = phone
        service["telephone"] = phone
    if reviews_url.startswith(("https://", "http://")):
        organization["sameAs"] = [reviews_url]
        service["sameAs"] = [reviews_url]
    website = {
        "@type": "WebSite", "@id": absolute("/#website"), "url": absolute("/"),
        "name": business, "description": description,
        "publisher": {"@id": absolute("/#organization")}, "inLanguage": "en-KE",
    }

    path = request.path_info.rstrip("/") or "/"
    name = (seo.get("title") or "").strip()
    page_description = (seo.get("description") or "").strip()
    if study:
        name = study.get("title") or name
        page_description = study.get("excerpt") or page_description
    elif post:
        name = post.title
        page_description = (post.seo_description or post.excerpt or page_description).strip()

    webpage = {
        "@type": "WebPage", "@id": absolute(path + "#webpage"), "url": absolute(path),
        "name": name or business, "description": page_description or description,
        "isPartOf": {"@id": absolute("/#website")},
        "about": {"@id": absolute("/#organization")}, "inLanguage": "en-KE",
    }
    graph = [organization, service, website, webpage]

    def breadcrumbs(items):
        return {
            "@type": "BreadcrumbList", "@id": absolute(path + "#breadcrumb"),
            "itemListElement": [
                {"@type": "ListItem", "position": position, "name": label, "item": absolute(item_path)}
                for position, (label, item_path) in enumerate(items, start=1)
            ],
        }

    if post:
        article_path = f"/blog/{post.slug}"
        article = {
            "@type": "BlogPosting", "@id": absolute(article_path + "#article"),
            "mainEntityOfPage": {"@id": absolute(article_path + "#webpage")},
            "headline": post.title,
            "description": (post.seo_description or post.excerpt or "").strip(),
            "url": absolute(article_path),
            "datePublished": _iso_datetime(post.published_at or post.created_at),
            "dateModified": _iso_datetime(post.updated_at or post.published_at or post.created_at),
            "author": {"@type": "Organization", "name": business, "url": absolute("/")},
            "publisher": {"@type": "Organization", "name": business,
                          "logo": {"@type": "ImageObject", "url": logo_url}},
            "inLanguage": "en-KE", "isPartOf": {"@id": absolute("/#website")},
        }
        if post.featured_image:
            article["image"] = [_media_url(request, post.featured_image)]
        if post.category:
            article["articleSection"] = post.category.name
        graph.extend([article, breadcrumbs([("Home", "/"), ("Blog", "/blog"), (post.title, article_path)])])
    elif study:
        article_path = f"/work/success-stories/{study['slug']}"
        graph.extend([
            {"@type": "Article", "@id": absolute(article_path + "#article"),
             "mainEntityOfPage": {"@id": absolute(article_path + "#webpage")},
             "headline": study.get("title", ""), "description": (study.get("excerpt") or "").strip(),
             "url": absolute(article_path),
             "author": {"@type": "Organization", "name": business},
             "publisher": {"@type": "Organization", "name": business,
                           "logo": {"@type": "ImageObject", "url": logo_url}},
             "image": study.get("hero_image_abs") or study.get("card_image_abs") or logo_url,
             "inLanguage": "en-KE"},
            breadcrumbs([("Home", "/"), ("Success Stories", "/work/success-stories"),
                         (study.get("title", ""), article_path)]),
        ])
    elif endpoint == "blog_index":
        graph.append(breadcrumbs([("Home", "/"), ("Blog", "/blog")]))
    return {"@context": "https://schema.org", "@graph": graph}


def site_context(request):
    path = request.path_info.rstrip("/") or "/"
    defaults = _json("page_seo_defaults.json", {}).get("pages", [])
    seo = next((dict(row) for row in defaults if isinstance(row, dict) and
                (row.get("path", "").rstrip("/") or "/") == path), {})
    study = _case_study_for_path(path, request)
    post = None

    if study:
        title = f"{study.get('title', '')} Case Study | AfriPixel"
        description = (study.get("excerpt") or "").strip()
        image = study.get("hero_image_abs") or study.get("card_image_abs")
        seo = {"title": title, "description": description, "canonical_url": _absolute_url(request, path),
               "og_title": title, "og_description": description, "og_image": image, "noindex": False}
    elif path.startswith("/blog/") and path != "/blog" and legacy_database_exists():
        try:
            from apps.blog.models import BlogPost
            post = BlogPost.objects.filter(slug=path.rsplit("/", 1)[-1], status="published").select_related("category").first()
            if post:
                title = (post.seo_title or post.title or "").strip()
                if title and "AfriPixel" not in title:
                    title = f"{title} | AfriPixel"
                description = (post.seo_description or post.excerpt or "").strip()
                seo = {"title": title, "description": description, "canonical_url": _absolute_url(request, path),
                       "og_title": title, "og_description": description,
                       "og_image": _media_url(request, post.featured_image) if post.featured_image else "",
                       "noindex": False}
        except Exception:
            post = None

    if legacy_database_exists():
        try:
            from apps.website.models import PageSeo
            item = PageSeo.objects.filter(path=path).first()
            if item:
                seo = {"title": item.title or "", "description": item.description or "",
                       "canonical_url": item.canonical_url or _absolute_url(request, path),
                       "og_title": item.og_title or item.title or "",
                       "og_description": item.og_description or item.description or "",
                       "og_image": _media_url(request, item.og_image) if item.og_image else "",
                       "noindex": item.noindex}
        except Exception:
            pass

    default_image = os.getenv("DEFAULT_OG_IMAGE", "").strip()
    if default_image:
        default_image = _media_url(request, default_image)
    else:
        default_image = _absolute_url(request, "img/afripixel-logo.png")
    seo.setdefault("canonical_url", _absolute_url(request, path) if path != "/" else "")
    seo.setdefault("noindex", False)
    schema = _schema_for_request(request, seo, study=study, post=post, default_image=default_image)

    logo_cfg = _json("client_logos.json", {})
    logo_dir = str(logo_cfg.get("static_dir") or "img/clients").replace("\\", "/").strip("/")
    logo_entries = []
    for row in logo_cfg.get("logos", []) if isinstance(logo_cfg, dict) else []:
        if isinstance(row, str):
            external = row.startswith(("https://", "http://"))
            alt = Path(row).stem.replace("-", " ").replace("_", " ").title()
            logo_entries.append({"src": row, "alt": alt, "external": external, "placeholder": False})
        elif isinstance(row, dict):
            src = row.get("url") or row.get("file") or row.get("image") or ""
            logo_entries.append({"src": src, "alt": row.get("alt") or row.get("name") or "Client",
                                 "external": bool(row.get("url")), "placeholder": bool(row.get("placeholder"))})

    tracking = {
        "ga4_id": os.getenv("GA4_ID", ""), "google_ads_id": os.getenv("GOOGLE_ADS_ID", ""),
        "meta_pixel_id": os.getenv("META_PIXEL_ID", ""),
        "search_console_verification": os.getenv("SEARCH_CONSOLE_VERIFICATION", ""),
        "form_ads_labels": {key: os.getenv(env, "") for key, env in {
            "contact": "GOOGLE_ADS_LABEL_CONTACT", "real_estate": "GOOGLE_ADS_LABEL_REAL_ESTATE",
            "virtual_tours": "GOOGLE_ADS_LABEL_VIRTUAL_TOURS",
            "digital_marketing": "GOOGLE_ADS_LABEL_DIGITAL_MARKETING",
            "content_creation": "GOOGLE_ADS_LABEL_CONTENT_CREATION"}.items()},
        "debug": os.getenv("TRACKING_DEBUG", "false").lower() in {"1", "true", "yes", "on"},
    }
    system_data = _json("custom_systems.json", {})
    from apps.integrations.google_reviews import get_reviews, safe_external_url
    reviews, maps_uri = get_reviews()
    try:
        grid_columns = max(1, min(6, int(os.getenv("GOOGLE_REVIEWS_GRID_COLUMNS", "3"))))
    except ValueError:
        grid_columns = 3
    active_columns = min(len(reviews), grid_columns) if reviews else grid_columns
    try:
        embed_height = max(280, min(1400, int(os.getenv("GOOGLE_REVIEWS_EMBED_HEIGHT", "520"))))
    except ValueError:
        embed_height = 520
    return {
        "site_url": settings.SITE_URL, "tracking": tracking, "seo_meta": seo, "schema_ld": schema,
        "admin_user": request.session.get("admin_user", ""), "admin_role": request.session.get("admin_role", ""),
        "admin_role_label": request.session.get("admin_role_label", ""),
        "tinymce_api_key": settings.TINYMCE_API_KEY, "nav_custom_systems": system_data.get("systems", []),
        "client_logo_entries": logo_entries, "client_logo_static_rel": logo_dir,
        "client_logos_label": logo_cfg.get("label", "Some of the Brands We Worked With"),
        "client_logos_columns": logo_cfg.get("columns", 5),
        "client_logos_marquee_sec": logo_cfg.get("marquee_seconds", 38),
        "google_reviews_embed_src": safe_external_url(os.getenv("GOOGLE_REVIEWS_EMBED_SRC", ""), require_https=True),
        "google_business_reviews_url": safe_external_url(os.getenv("GOOGLE_BUSINESS_REVIEWS_URL", "")),
        "google_reviews_maps_link": maps_uri or safe_external_url(os.getenv("GOOGLE_BUSINESS_REVIEWS_URL", "")),
        "google_reviews_embed_height": embed_height, "google_place_reviews": reviews,
        "google_reviews_grid_columns": grid_columns, "google_reviews_active_columns": active_columns,
    }