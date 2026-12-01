import json
import os
import re
import secrets
import smtplib
import string
import socket
import time
import csv
import io
import urllib.error
import urllib.parse
import urllib.request
from functools import wraps
from json import dumps
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import getaddresses
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    Response,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from flask_sitemap import Sitemap
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__, static_folder="assets")
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.jinja_env.auto_reload = True


def _load_dotenv(dotenv_path=".env"):
    """Minimal .env loader for local development (last duplicate key in file wins)."""
    env_file = os.path.join(app.root_path, dotenv_path)
    if not os.path.exists(env_file):
        return
    parsed = {}
    with open(env_file, "r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                parsed[key] = value
    for key, value in parsed.items():
        if key not in os.environ:
            os.environ[key] = value
        elif not str(os.environ.get(key, "")).strip() and value:
            os.environ[key] = value


_load_dotenv()


def resolve_database_url():
    """
    Database connection (PyMySQL + SQLAlchemy).

    Option A — single URL (overrides everything):
      DATABASE_URL=mysql+pymysql://user:pass@localhost/dbname?charset=utf8mb4

    Option B — cPanel-style separate fields (recommended):
      DB_NAME=afripixe_afripixel
      DB_USER=afripixe_user
      DB_PASSWORD=your_password
      DB_HOST=localhost          # optional, default localhost
    """
    explicit = (os.getenv("DATABASE_URL") or "").strip()
    if explicit:
        return explicit

    db_name = (os.getenv("DB_NAME") or os.getenv("DB_DATABASE") or "").strip()
    db_user = (os.getenv("DB_USER") or os.getenv("DB_USERNAME") or "").strip()
    db_password = os.getenv("DB_PASSWORD", "")

    if db_name and db_user:
        host = (os.getenv("DB_HOST") or "localhost").strip()
        port = (os.getenv("DB_PORT") or "").strip()
        user = urllib.parse.quote_plus(db_user)
        host_part = f"{host}:{port}" if port else host
        if db_password:
            password = urllib.parse.quote_plus(db_password)
            authority = f"{user}:{password}@{host_part}"
        else:
            authority = f"{user}@{host_part}"
        return f"mysql+pymysql://{authority}/{db_name}?charset=utf8mb4"

    return "sqlite:///afripixel.db"


app.config["SECRET_KEY"] = (os.getenv("SECRET_KEY") or "").strip() or "change-me-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = resolve_database_url()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


def _configure_database(flask_app):
    """Pool settings for MySQL/MariaDB on shared hosting."""
    uri = (flask_app.config.get("SQLALCHEMY_DATABASE_URI") or "").lower()
    if uri.startswith("mysql"):
        flask_app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "pool_pre_ping": True,
            "pool_recycle": 280,
        }


_configure_database(app)


def _configure_site_settings(flask_app):
    """SITE_URL / SITE_BASE_PATH for sitemap, canonicals, and robots.txt."""
    site_url = (os.getenv("SITE_URL") or "").strip().rstrip("/")
    base_path = (os.getenv("SITE_BASE_PATH") or "").strip().rstrip("/")
    if base_path and not base_path.startswith("/"):
        base_path = f"/{base_path}"
    flask_app.config["SITE_URL"] = site_url
    flask_app.config["SITE_BASE_PATH"] = base_path

    flask_env = (os.getenv("FLASK_ENV") or "development").strip().lower()
    use_server_name = os.getenv("FLASK_USE_SERVER_NAME", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )

    if site_url:
        parsed = urllib.parse.urlparse(site_url)
        if parsed.scheme:
            flask_app.config["PREFERRED_URL_SCHEME"] = parsed.scheme
        # SERVER_NAME makes Flask reject other Host headers (e.g. 127.0.0.1) → 404 locally.
        if parsed.netloc and (flask_env == "production" or use_server_name):
            flask_app.config["SERVER_NAME"] = parsed.netloc

    flask_app.config["SITEMAP_URL_SCHEME"] = flask_app.config.get("PREFERRED_URL_SCHEME", "https")
    if base_path:
        flask_app.config["APPLICATION_ROOT"] = base_path


_configure_site_settings(app)
db = SQLAlchemy(app)
ext = Sitemap(app=app)


def _static_root():
    folder = Path(app.static_folder or "assets")
    return folder if folder.is_absolute() else Path(app.root_path) / folder


def list_project_portfolio_files(static_relative_dir: str):
    """
    Sorted GIF filenames inside a path under the Flask static folder
    (default: img/project/website and img/project/virtualtour).
    Filename order (e.g. 01-demo.gif) controls display order.
    """
    rel = static_relative_dir.replace("\\", "/").strip("/")
    base = _static_root() / rel
    if not base.is_dir():
        return []
    names = sorted(
        f.name
        for f in base.iterdir()
        if f.is_file() and f.suffix.lower() == ".gif"
    )
    return names


CLIENT_LOGO_STATIC_DIR = os.getenv("CLIENT_LOGO_STATIC_DIR", "img/clients")
_CLIENT_LOGO_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


def list_client_logo_files(static_relative_dir=None):
    """
    Sorted image filenames under static/img/clients (or CLIENT_LOGO_STATIC_DIR).
    Drop logo files here to show them in the client logos marquee.
    """
    rel = (static_relative_dir or CLIENT_LOGO_STATIC_DIR).replace("\\", "/").strip("/")
    base = _static_root() / rel
    if not base.is_dir():
        return []
    return sorted(
        f.name
        for f in base.iterdir()
        if f.is_file()
        and not f.name.startswith(".")
        and f.suffix.lower() in _CLIENT_LOGO_SUFFIXES
    )


def _client_logos_json_path():
    override = (os.getenv("CLIENT_LOGOS_JSON") or "").strip()
    if override:
        return override if os.path.isabs(override) else str(Path(app.root_path) / override)
    return str(Path(app.root_path) / "data" / "client_logos.json")


def load_client_logos_config():
    """Load data/client_logos.json (or CLIENT_LOGOS_JSON)."""
    path = _client_logos_json_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {}


def _client_logo_alt_from_filename(name):
    stem = name.rsplit(".", 1)[0] if "." in name else name
    return stem.replace("-", " ").replace("_", " ").strip().title() or "Client logo"


def build_client_logo_entries():
    """
    Marquee logos from data/client_logos.json and/or files in static/img/clients.
    Each entry: {src, alt, external, placeholder}.
    Placeholder rows (no image) render as text-only brand tiles.
    """
    cfg = load_client_logos_config()
    static_rel = (cfg.get("static_dir") or CLIENT_LOGO_STATIC_DIR).replace("\\", "/").strip("/")
    label = (cfg.get("label") or "Some of the Brands We Worked With").strip()
    entries = []
    seen = set()

    def add_entry(src, alt="", external=False, placeholder=False):
        alt_clean = (alt or "").strip()
        if placeholder or not (src or "").strip():
            if not alt_clean:
                return
            key = f"placeholder:{alt_clean.lower()}"
            if key in seen:
                return
            seen.add(key)
            entries.append(
                {
                    "src": "",
                    "alt": alt_clean,
                    "external": False,
                    "placeholder": True,
                }
            )
            return
        key = src.strip()
        if not key or key in seen:
            return
        seen.add(key)
        entries.append(
            {
                "src": key,
                "alt": (alt_clean or _client_logo_alt_from_filename(key.split("/")[-1])).strip(),
                "external": bool(external),
                "placeholder": False,
            }
        )

    logos_cfg = cfg.get("logos")
    if isinstance(logos_cfg, list):
        for row in logos_cfg:
            if isinstance(row, str):
                fname = row.strip()
                if fname.lower().startswith(("http://", "https://")):
                    add_entry(fname, external=True)
                else:
                    add_entry(fname)
            elif isinstance(row, dict):
                url = (row.get("url") or "").strip()
                file_name = (row.get("file") or row.get("image") or "").strip()
                alt = (row.get("alt") or row.get("name") or "").strip()
                is_placeholder = bool(row.get("placeholder")) or (not url and not file_name and bool(alt))
                if is_placeholder:
                    add_entry("", alt=alt, placeholder=True)
                elif url:
                    add_entry(url, alt=alt, external=True)
                elif file_name:
                    add_entry(file_name, alt=alt)

    for fname in list_client_logo_files(static_rel):
        add_entry(fname)

    columns = 5
    try:
        columns = max(3, min(8, int(cfg.get("columns") or 5)))
    except (TypeError, ValueError):
        columns = 5

    n = len(entries)
    raw_sec = float(cfg.get("marquee_seconds") or 0) if cfg else 0
    if raw_sec > 0:
        marquee_sec = max(20, min(120, raw_sec))
    else:
        marquee_sec = max(26, min(68, 12 + n * 4))

    return {
        "client_logo_entries": entries,
        "client_logo_static_rel": static_rel,
        "client_logos_label": label,
        "client_logos_columns": columns,
        "client_logos_marquee_sec": marquee_sec,
    }


CASE_STUDY_STATIC_DIR = os.getenv("CASE_STUDY_STATIC_DIR", "img/case-studies").replace("\\", "/").strip("/")


def _case_studies_json_path():
    override = (os.getenv("CASE_STUDIES_JSON") or "").strip()
    if override:
        return override if os.path.isabs(override) else str(Path(app.root_path) / override)
    return str(Path(app.root_path) / "data" / "case_studies.json")


def load_case_studies_config():
    """Load data/case_studies.json (or CASE_STUDIES_JSON)."""
    path = _case_studies_json_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {}


def _case_study_image_src(study, kind="card"):
    slug = (study.get("slug") or "").strip()
    if not slug:
        return ""
    static_rel = f"{CASE_STUDY_STATIC_DIR}/{slug}"
    filename = (study.get(f"{kind}_image") or "").strip()
    if not filename:
        filename = "card.jpg" if kind == "card" else "hero.jpg"
    path = _static_root() / static_rel.replace("/", os.sep) / filename
    if path.is_file():
        return url_for("static", filename=f"{static_rel}/{filename}")
    return (study.get(f"{kind}_image_url") or "").strip()


def enrich_case_study(study):
    slug = (study.get("slug") or "").strip()
    out = dict(study)
    out["slug"] = slug
    out["card_image_src"] = _case_study_image_src(study, "card")
    out["hero_image_src"] = _case_study_image_src(study, "hero")
    return out


def get_case_studies():
    cfg = load_case_studies_config()
    rows = cfg.get("studies")
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        slug = (row.get("slug") or "").strip()
        if not slug:
            continue
        out.append(enrich_case_study(row))
    return out


def get_case_study_by_slug(slug):
    needle = (slug or "").strip()
    if not needle:
        return None
    for study in get_case_studies():
        if study.get("slug") == needle:
            return study
    return None


def get_case_study_categories():
    cats = []
    for study in get_case_studies():
        cat = (study.get("category") or "").strip()
        if cat and cat not in cats:
            cats.append(cat)
    return cats


CUSTOM_SYSTEM_STATIC_DIR = os.getenv("CUSTOM_SYSTEM_STATIC_DIR", "img/custom-systems").replace("\\", "/").strip("/")
CUSTOM_SYSTEM_VIDEO_DIR = os.getenv("CUSTOM_SYSTEM_VIDEO_DIR", "videos/custom-systems").replace("\\", "/").strip("/")


def _custom_systems_json_path():
    override = (os.getenv("CUSTOM_SYSTEMS_JSON") or "").strip()
    if override:
        return override if os.path.isabs(override) else str(Path(app.root_path) / override)
    return str(Path(app.root_path) / "data" / "custom_systems.json")


def load_custom_systems_config():
    """Load data/custom_systems.json (or CUSTOM_SYSTEMS_JSON)."""
    path = _custom_systems_json_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {}


def _custom_system_media_src(system, filename, kind="image"):
    slug = (system.get("slug") or "").strip()
    name = (filename or "").strip()
    if not slug or not name:
        return ""
    if kind == "video":
        static_rel = f"{CUSTOM_SYSTEM_VIDEO_DIR}/{slug}"
    else:
        static_rel = f"{CUSTOM_SYSTEM_STATIC_DIR}/{slug}"
    path = _static_root() / static_rel.replace("/", os.sep) / name
    if path.is_file():
        return url_for("static", filename=f"{static_rel}/{name}")
    return ""


def _enrich_screenshot_slots(system, slots_key):
    slug = (system.get("slug") or "").strip()
    rows = system.get(slots_key) if isinstance(system.get(slots_key), list) else []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        slot = dict(row)
        slot_id = (slot.get("slot") or "").strip()
        candidates = []
        if slot_id:
            candidates.extend(
                [
                    f"{slot_id}.webp",
                    f"{slot_id}.png",
                    f"{slot_id}.jpg",
                    f"{slot_id}.jpeg",
                ]
            )
        src = ""
        for candidate in candidates:
            src = _custom_system_media_src(system, candidate, kind="image")
            if src:
                break
        slot["src"] = src
        slot["placeholder"] = not bool(src)
        out.append(slot)
    return out


def _resolve_custom_system_image(system, preferred_name, fallbacks):
    candidates = []
    preferred = (preferred_name or "").strip()
    if preferred:
        candidates.append(preferred)
    candidates.extend(fallbacks or [])
    seen = set()
    for name in candidates:
        key = (name or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        src = _custom_system_media_src(system, key, kind="image")
        if src:
            return src
    return ""


def enrich_custom_system(system, index=0, total=0):
    slug = (system.get("slug") or "").strip()
    out = dict(system)
    out["slug"] = slug
    out["card_image_src"] = _resolve_custom_system_image(
        system,
        system.get("card_image"),
        ("card.webp", "card.png", "card.jpg", "card.jpeg", "hero.webp", "hero.png", "hero.jpg"),
    )
    out["hero_image_src"] = _resolve_custom_system_image(
        system,
        system.get("hero_image"),
        ("hero.webp", "hero.png", "hero.jpg", "hero.jpeg", "desktop-1.webp", "desktop-1.png", "desktop-1.jpg"),
    )
    out["screenshots_main"] = _enrich_screenshot_slots(system, "screenshots_main")
    out["screenshots_additional"] = _enrich_screenshot_slots(system, "screenshots_additional")

    video = system.get("video") if isinstance(system.get("video"), dict) else {}
    video_out = dict(video)
    video_file = (video.get("filename") or "").strip()
    poster_file = (video.get("poster") or "").strip()
    video_out["src"] = _custom_system_media_src(system, video_file, kind="video") if video_file else ""
    video_out["poster_src"] = _custom_system_media_src(system, poster_file, kind="image") if poster_file else ""
    # Convention fallbacks when filename is left blank for later upload.
    if not video_out["src"]:
        for candidate in (f"{slug}.mp4", f"{slug}.webm", "walkthrough.mp4", "walkthrough.webm"):
            video_out["src"] = _custom_system_media_src(system, candidate, kind="video")
            if video_out["src"]:
                video_out["filename"] = candidate
                break
    if not video_out["poster_src"]:
        for candidate in ("video-poster.jpg", "video-poster.webp", "video-poster.png", "hero.png", "hero.jpg", "desktop-1.png"):
            video_out["poster_src"] = _custom_system_media_src(system, candidate, kind="image")
            if video_out["poster_src"]:
                break
    out["video"] = video_out
    out["index"] = index
    out["total"] = total
    return out


CUSTOM_SYSTEM_NAV_ORDER = (
    "ticketing-system",
    "membership-and-certification",
    "ai-based-system",
    "hr-operations-hospitals",
    "construction-industry",
    "custom-e-commerce",
)


def get_custom_systems():
    cfg = load_custom_systems_config()
    rows = cfg.get("systems")
    if not isinstance(rows, list):
        return []
    prepared = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        slug = (row.get("slug") or "").strip()
        if not slug:
            continue
        prepared.append(row)
    total = len(prepared)
    return [enrich_custom_system(row, index=i, total=total) for i, row in enumerate(prepared)]


def get_nav_custom_systems():
    systems = get_custom_systems()
    rank = {slug: index for index, slug in enumerate(CUSTOM_SYSTEM_NAV_ORDER)}
    return sorted(systems, key=lambda system: rank.get(system.get("slug"), len(rank)))


def get_custom_system_by_slug(slug):
    needle = (slug or "").strip()
    if not needle:
        return None
    for system in get_custom_systems():
        if system.get("slug") == needle:
            return system
    return None


def build_custom_systems_page_context():
    cfg = load_custom_systems_config()
    page = cfg.get("page") if isinstance(cfg.get("page"), dict) else {}
    systems = get_custom_systems()
    hero_filename = (page.get("hero_image") or "hero.jpg").strip()
    hero_rel = f"{CUSTOM_SYSTEM_STATIC_DIR}/landing/{hero_filename}"
    hero_path = _static_root() / hero_rel.replace("/", os.sep)
    hero_src = url_for("static", filename=hero_rel) if hero_path.is_file() else ""
    return {
        "cs_page": page,
        "custom_systems": systems,
        "cs_hero_title": (page.get("headline") or "").strip(),
        "cs_hero_supporting": (page.get("supporting_copy") or "").strip(),
        "cs_hero_image_src": hero_src,
        "cs_hero_image_alt": (page.get("hero_image_alt") or "AfriPixel Custom Systems").strip(),
    }


def _website_portfolios_json_path():
    override = (os.getenv("WEBSITE_PORTFOLIOS_JSON") or "").strip()
    if override:
        return override
    return str(Path(app.root_path) / "data" / "website_portfolios.json")


def load_website_portfolios_config():
    path = _website_portfolios_json_path()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _enrich_portfolio_project(project, page_slug):
    row = dict(project or {})
    preview_dir = (row.get("preview_dir") or row.get("slug") or "").strip()
    devices = {}
    if preview_dir:
        base = f"img/work-pages/{page_slug}/{preview_dir}"
        for device in ("desktop", "tablet", "mobile"):
            rel = f"{base}/{device}.jpg"
            abs_path = _static_root() / rel.replace("/", os.sep)
            if not abs_path.is_file():
                rel_png = f"{base}/{device}.png"
                abs_png = _static_root() / rel_png.replace("/", os.sep)
                if abs_png.is_file():
                    rel = rel_png
                    abs_path = abs_png
            if abs_path.is_file():
                devices[device] = url_for("static", filename=rel)
    row["previews"] = devices
    row["has_previews"] = bool(devices)
    return row


def get_website_portfolio(kind):
    cfg = load_website_portfolios_config()
    page = cfg.get(kind)
    if not isinstance(page, dict):
        return None
    out = dict(page)
    page_slug = (out.get("slug") or kind).strip()
    projects = out.get("projects") if isinstance(out.get("projects"), list) else []
    out["projects"] = [_enrich_portfolio_project(p, page_slug) for p in projects if isinstance(p, dict)]
    spotlight = out.get("spotlight")
    if isinstance(spotlight, dict):
        out["spotlight"] = _enrich_portfolio_project(spotlight, page_slug)
    return out


def build_website_portfolio_context(kind):
    page = get_website_portfolio(kind)
    if not page:
        abort(404)
    return {"portfolio": page, "portfolio_kind": kind}


def _resolve_success_stories_hero_image(page, studies):
    """Hero image for /work/success-stories (URL → static hero asset → study → fallback)."""
    page = page if isinstance(page, dict) else {}
    default_alt = (page.get("hero_image_alt") or "Analytics and growth metrics dashboard").strip()

    url = (page.get("hero_image_url") or "").strip()
    if url:
        return url, default_alt

    for name in ("success-stories-hero.png", "success-stories-hero.jpg", "success-stories-hero.webp"):
        static_rel = f"img/case-studies/{name}"
        if (_static_root() / static_rel.replace("/", os.sep)).is_file():
            return url_for("static", filename=static_rel), default_alt

    featured_slug = (page.get("hero_featured_slug") or "").strip()
    if featured_slug:
        for study in studies:
            if study.get("slug") == featured_slug and study.get("hero_image_src"):
                return study["hero_image_src"], f"{study.get('title', 'Case study')} — success story"

    for study in studies:
        if study.get("hero_image_src"):
            return study["hero_image_src"], f"{study.get('title', 'Case study')} — success story"

    return (
        "https://images.unsplash.com/photo-1551288049-bebda4e38f71?auto=format&fit=crop&w=1400&q=80",
        default_alt,
    )


def build_success_stories_page_context():
    cfg = load_case_studies_config()
    page = cfg.get("page") if isinstance(cfg.get("page"), dict) else {}
    studies = get_case_studies()
    hero_src, hero_alt = _resolve_success_stories_hero_image(page, studies)
    return {
        "case_studies": studies,
        "case_study_categories": get_case_study_categories(),
        "ss_hero_title": (page.get("hero_title") or "Real Results. Real Growth. Real Impact.").strip(),
        "ss_hero_subtitle": (
            page.get("hero_subtitle")
            or "Data-backed success stories from businesses that transformed their digital presence with AfriPixel."
        ).strip(),
        "ss_hero_image_src": hero_src,
        "ss_hero_image_alt": hero_alt,
    }


WEBSITE_GIF_STATIC_DIR = os.getenv("WEBSITE_GIF_STATIC_DIR", "img/project/website")
VIRTUALTOUR_GIF_STATIC_DIR = os.getenv("VIRTUALTOUR_GIF_STATIC_DIR", "img/project/virtualtour")
FEATURED_PROJECTS_STATIC_BASE = (
    os.getenv("FEATURED_PROJECTS_STATIC_BASE", "img/project/featured").replace("\\", "/").strip("/")
)


SMTP_HOST = os.getenv("SMTP_HOST", "mail.afripixelsolutions.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "emails@afripixelsolutions.com")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes", "on"}
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() in {"1", "true", "yes", "on"}
SMTP_TIMEOUT = int(os.getenv("SMTP_TIMEOUT", "45"))
SMTP_SEND_MAX_ATTEMPTS = max(1, int(os.getenv("SMTP_SEND_MAX_ATTEMPTS", "2")))
MAIL_FROM = os.getenv("MAIL_FROM", SMTP_USERNAME)
MAIL_TO = os.getenv("MAIL_TO", "support@afripixelsolutions.com")
MAIL_CC = (os.getenv("MAIL_CC", "jane@afripixelsolutions.com") or "").strip()
EMAIL_LOG_PATH = os.getenv("EMAIL_LOG_PATH", os.path.join("tmp", "email-delivery.log"))

# Tracking / SEO integrations
GA4_ID = (os.getenv("GA4_ID") or "").strip()
GOOGLE_ADS_ID = (os.getenv("GOOGLE_ADS_ID") or "").strip()  # Format: AW-XXXXXXX
META_PIXEL_ID = (os.getenv("META_PIXEL_ID") or "").strip()
SEARCH_CONSOLE_VERIFICATION = (os.getenv("SEARCH_CONSOLE_VERIFICATION") or "").strip()
TRACKING_DEBUG = (os.getenv("TRACKING_DEBUG", "false") or "").strip().lower() in {"1", "true", "yes", "on"}


def _safe_public_url(value, *, allow_http=False):
    """Strip and return URL only if it looks embeddable (https by default)."""
    v = (value or "").strip()
    if not v or len(v) > 4000:
        return ""
    low = v.lower()
    if low.startswith("https://"):
        return v
    if allow_http and low.startswith("http://"):
        return v
    return ""


def _safe_tour_url(value):
    """HTTPS-only links for external virtual tour viewers (Matterport, Kuula, etc.)."""
    return _safe_public_url(value, allow_http=False)


def _title_case_phrase(value):
    s = (value or "").strip()
    if not s:
        return ""
    return string.capwords(s.lower())


def _virtual_tours_config_path():
    override = (os.getenv("VIRTUAL_TOURS_JSON") or "").strip()
    if override:
        p = Path(override)
        return str(p if p.is_absolute() else Path(app.root_path) / p)
    return str(Path(app.root_path) / "data" / "virtual_tours.json")


def _real_estate_featured_videos_path():
    override = (os.getenv("REAL_ESTATE_FEATURED_VIDEOS_JSON") or "").strip()
    if override:
        p = Path(override)
        return str(p if p.is_absolute() else Path(app.root_path) / p)
    return str(Path(app.root_path) / "data" / "real_estate_featured_videos.json")


def load_real_estate_featured_videos_config():
    """Load data/real_estate_featured_videos.json (or REAL_ESTATE_FEATURED_VIDEOS_JSON)."""
    path = _real_estate_featured_videos_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {}


def _youtube_video_id_from_url(url):
    """Extract YouTube video id from watch, youtu.be, embed, shorts, or live URLs."""
    s = (url or "").strip()
    if not s:
        return ""
    try:
        parsed = urllib.parse.urlparse(s)
    except (ValueError, AttributeError):
        return ""
    host = (parsed.netloc or "").lower()
    path = (parsed.path or "").strip("/")
    query = urllib.parse.parse_qs(parsed.query)
    if "youtu.be" in host:
        return (path.split("/")[0] if path else "")[:64]
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        parts = path.split("/") if path else []
        if len(parts) >= 2 and parts[0] == "embed":
            return parts[1].split("?")[0][:64]
        if len(parts) >= 2 and parts[0] in ("shorts", "live"):
            return parts[1].split("?")[0][:64]
        v = (query.get("v") or [None])[0]
        if v:
            return v[:64]
    return ""


def _re_global_default(defaults_dict, key):
    """
    Return cleaned string if ``key`` is present in defaults, else ``None`` (field unspecified).
    Allows ``\"meta\": \"\"`` to mean “hide meta for everyone unless a video overrides.”
    """
    if not isinstance(defaults_dict, dict) or key not in defaults_dict:
        return None
    v = defaults_dict[key]
    if v is None:
        return None
    return _clean(str(v))


def _re_field_state(raw_dict, *keys):
    """
    How a text field was set on one video row.

    - no matching key, or value ``null`` → ``unset`` (inherit defaults / fallback).
    - value ``\"\"`` → ``empty`` (hide that label in the template).
    - other string → ``text`` with the cleaned value.
    """
    for k in keys:
        if k not in raw_dict:
            continue
        v = raw_dict[k]
        if v is None:
            return ("unset", None)
        s = _clean(str(v))
        if s == "":
            return ("empty", None)
        return ("text", s)
    return ("unset", None)


def _re_resolve_meta_badge(state, local_text, global_str, fallback_str):
    if state == "text":
        return local_text
    if state == "empty":
        return ""
    if global_str is not None:
        return global_str
    return fallback_str


def _re_resolve_title(state, local_text, global_str, numbered_fallback):
    if state == "text":
        return local_text
    if state == "empty":
        return ""
    if global_str is not None:
        return global_str
    return numbered_fallback


def _normalize_youtube_showcase_entry(raw):
    if isinstance(raw, str):
        return {"url": raw.strip(), "raw_fields": {}}
    if isinstance(raw, dict):
        u = raw.get("url") or raw.get("link") or raw.get("youtube") or raw.get("href")
        return {"url": _clean(u), "raw_fields": raw}
    return None


def _youtube_showcase_card(
    norm,
    defaults_dict,
    *,
    filter_tag,
    card_index,
    fallback_badge,
    fallback_meta,
    numbered_title_prefix="Featured walkthrough",
    iframe_fallback="Video showcase",
):
    """Shared YouTube embed card fields (real-estate showcase + content-creation portfolio)."""
    if not norm or not norm.get("url"):
        return None
    vid = _youtube_video_id_from_url(norm["url"])
    if not vid:
        return None

    fd = norm["raw_fields"]
    t_st, t_txt = _re_field_state(fd, "title", "name", "heading")
    m_st, m_txt = _re_field_state(fd, "meta", "subtitle", "location", "description")
    b_st, b_txt = _re_field_state(fd, "badge", "label", "tag")

    title = _re_resolve_title(
        t_st,
        t_txt,
        _re_global_default(defaults_dict, "title"),
        f"{numbered_title_prefix} {card_index}",
    )
    meta = _re_resolve_meta_badge(
        m_st,
        m_txt,
        _re_global_default(defaults_dict, "meta"),
        fallback_meta,
    )
    badge_fallback = filter_tag or fallback_badge
    badge = _re_resolve_meta_badge(
        b_st,
        b_txt,
        _re_global_default(defaults_dict, "badge"),
        badge_fallback,
    )

    iframe_title = title if title else iframe_fallback
    embed = f"https://www.youtube-nocookie.com/embed/{vid}?rel=0&modestbranding=1"
    return {
        "embed_src": embed,
        "title": title,
        "meta": meta,
        "badge": badge,
        "iframe_title": iframe_title,
        "tag": filter_tag or "",
    }


def real_estate_featured_video_cards(cfg):
    """
    Build embed-ready cards from ``videos`` in the JSON config.

    **Empty list**

    Use ``\"videos\": []`` — no cards render (header/grid hidden in template when empty).

    **Text fields (title, meta, badge)**

    - **Omit** the key, or set **`null`** → inherit ``defaults``, then built-in fallback (meta/badge only).
    - **Set `\"\"`** → that line is hidden (no heading, no meta row, no badge).

    **Root ``defaults``**

    Same rules: omit key = nothing global for that field; ``\"\"`` = global empty; string = shared text.

    **Each video** should include ``url`` (or ``link`` / ``youtube`` / ``href``). Other keys: ``title``,
    ``meta``, ``badge`` (aliases: ``name``, ``heading``; ``subtitle``, ``location``, ``description``;
    ``label``, ``tag``). Plain string entries are still ``{ "url": "..." }`` with all fields unset.

    Template hides badge row, ``<h3>``, or meta paragraph when the resolved string is empty.
    """
    fallback_badge = "Reference walkthrough"
    fallback_meta = "Reference walkthrough · Nairobi & regional campaigns"
    out = []
    rows = cfg.get("videos") if isinstance(cfg, dict) else None
    if not isinstance(rows, list):
        return out
    defaults_dict = cfg.get("defaults") if isinstance(cfg, dict) else {}
    if not isinstance(defaults_dict, dict):
        defaults_dict = {}

    for row in rows:
        norm = _normalize_youtube_showcase_entry(row)
        card = _youtube_showcase_card(
            norm,
            defaults_dict,
            filter_tag="",
            card_index=len(out) + 1,
            fallback_badge=fallback_badge,
            fallback_meta=fallback_meta,
            numbered_title_prefix="Featured walkthrough",
            iframe_fallback="Real estate video showcase",
        )
        if card:
            out.append(card)
    return out


def load_virtual_tours_config():
    """Load data/virtual_tours.json (or VIRTUAL_TOURS_JSON)."""
    path = _virtual_tours_config_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {}


DEFAULT_VIRTUAL_TOUR_SAMPLES = [
    {
        "title": "Luxury Penthouse",
        "category": "Real Estate",
        "rooms": "4 Rooms",
        "image": "https://images.unsplash.com/photo-1758957530781-4ff54e09bee2?crop=entropy&cs=tinysrgb&fit=max&fm=jpg&ixid=M3w3Nzg4Nzd8MHwxfHNlYXJjaHwxfHxsdXh1cnklMjBpbnRlcmlvciUyMGxpdmluZyUyMHJvb20lMjBwYW5vcmFtaWN8ZW58MXx8fHwxNzc2MjY3NDQ4fDA&ixlib=rb-4.1.0&q=80&w=1080",
        "tour_url": "",
    },
    {
        "title": "Modern Airbnb Suite",
        "category": "Airbnb",
        "rooms": "2 Rooms",
        "image": "https://images.unsplash.com/photo-1731336478850-6bce7235e320?crop=entropy&cs=tinysrgb&fit=max&fm=jpg&ixid=M3w3Nzg4Nzd8MHwxfHNlYXJjaHwxfHxob3RlbCUyMHJvb20lMjBsdXh1cnklMjBob3NwaXRhbGl0eXxlbnwxfHx8fDE3NzYyNjc0NTB8MA&ixlib=rb-4.1.0&q=80&w=1080",
        "tour_url": "",
    },
    {
        "title": "Corporate Office",
        "category": "Office Space",
        "rooms": "8 Rooms",
        "image": "https://images.unsplash.com/photo-1686100508812-c38b3593b301?crop=entropy&cs=tinysrgb&fit=max&fm=jpg&ixid=M3w3Nzg4Nzd8MHwxfHNlYXJjaHwxfHxvZmZpY2UlMjBzcGFjZSUyMGludGVyaW9yJTIwY29ycG9yYXRlfGVufDF8fHx8MTc3NjI2NzQ0OXww&ixlib=rb-4.1.0&q=80&w=1080",
        "tour_url": "",
    },
]


def _default_gif_title_from_filename(fname):
    stem = fname.rsplit(".", 1)[0] if "." in fname else fname
    readable = stem.replace("_", " ").replace("-", " ")
    return string.capwords(readable.lower())


def _gif_map_lookup(links, fname):
    """Return (title_override_or_None, url_str) from gif_tour_links entry."""
    if not isinstance(links, dict):
        return None, ""
    lower = {str(k).lower(): v for k, v in links.items()}
    raw = links.get(fname) or links.get(fname.lower()) or lower.get(str(fname).lower())
    if raw is None:
        return None, ""
    if isinstance(raw, dict):
        title = str(raw.get("title") or raw.get("name") or "").strip() or None
        u = raw.get("tour_url") or raw.get("url") or raw.get("link")
        return title, _safe_tour_url(u) if u else ""
    if isinstance(raw, str):
        return None, _safe_tour_url(raw)
    return None, ""


def _virtual_tour_card(
    *,
    title,
    tour_url,
    category="",
    rooms="",
    preview_is_gif=False,
    preview_static="",
    preview_image_url="",
):
    return {
        "title": title,
        "tour_url": tour_url,
        "category": (category or "").strip(),
        "rooms": (rooms or "").strip(),
        "preview_is_gif": bool(preview_is_gif),
        "preview_static": preview_static.replace("\\", "/").lstrip("/"),
        "preview_image_url": preview_image_url or "",
    }


def _virtual_tour_cards_from_defaults():
    out = []
    for row in DEFAULT_VIRTUAL_TOUR_SAMPLES:
        out.append(
            _virtual_tour_card(
                title=row["title"],
                tour_url=_safe_tour_url(row.get("tour_url")),
                category=row.get("category") or "",
                rooms=row.get("rooms") or "",
                preview_is_gif=False,
                preview_static="",
                preview_image_url=_safe_public_url(row["image"], allow_http=True),
            )
        )
    return out


def _gif_basename_on_disk(name, gif_set):
    """Match a configured basename to an actual file in ``gif_set`` (case-insensitive)."""
    if not name or not gif_set:
        return ""
    base = Path(str(name).strip()).name
    if not base:
        return ""
    if base in gif_set:
        return base
    low = base.lower()
    for fname in gif_set:
        if fname.lower() == low:
            return fname
    return ""


def _featured_projects_config_path():
    override = (os.getenv("FEATURED_PROJECTS_JSON") or "").strip()
    if override:
        p = Path(override)
        return str(p if p.is_absolute() else Path(app.root_path) / p)
    return str(Path(app.root_path) / "data" / "featured_projects.json")


def load_featured_projects_config():
    """Load data/featured_projects.json (or FEATURED_PROJECTS_JSON)."""
    path = _featured_projects_config_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {}


def build_featured_projects_page_context(cfg):
    """
    Featured Projects grid on website-development: GIF cards grouped by category folders.

    JSON keys:

    - ``base_dir`` — optional root under Flask ``static`` (default FEATURED_PROJECTS_STATIC_BASE).
    - ``section_title`` / ``section_subtitle`` — hero copy above filters.
    - ``categories`` — list of ``{ "label", "folder", "items" }``.

      - ``label`` — filter pill text (must match ``data-filter`` value).
      - ``folder`` — subfolder under ``base_dir`` containing ``.gif`` files (defaults from slugified label).
      - ``items`` — list of ``{ "gif"|"file", "title", "description", "href"|"link"|"url" }``
        or a bare string treated as gif basename only.

    Cards only render when the gif exists on disk (case-insensitive basename match).
    """
    root_base = FEATURED_PROJECTS_STATIC_BASE
    if isinstance(cfg, dict) and cfg.get("base_dir"):
        root_base = str(cfg["base_dir"]).replace("\\", "/").strip("/")
    categories = cfg.get("categories") if isinstance(cfg, dict) else None
    if not isinstance(categories, list):
        categories = []

    cards = []
    filter_labels = []
    seen_cat = set()

    for cat in categories:
        if not isinstance(cat, dict):
            continue
        label = _clean(cat.get("label") or cat.get("name") or cat.get("tag") or "")
        folder = _clean(cat.get("folder") or "")
        if not label:
            continue
        if not folder:
            folder = _slugify(label)
        if label not in seen_cat:
            seen_cat.add(label)
            filter_labels.append(label)

        dir_rel = f"{root_base}/{folder}".replace("//", "/")
        gif_names = list_project_portfolio_files(dir_rel)
        gif_set = set(gif_names)

        items = cat.get("items") or cat.get("projects") or []
        if not isinstance(items, list):
            items = []

        for raw_item in items:
            item = raw_item if isinstance(raw_item, dict) else {"gif": str(raw_item)}
            fname = item.get("gif") or item.get("file") or ""
            canonical = _gif_basename_on_disk(fname, gif_set)
            if not canonical:
                continue
            preview_static = f"{dir_rel}/{canonical}".replace("//", "/")
            title = _clean(item.get("title") or item.get("name") or "")
            if not title:
                title = _default_gif_title_from_filename(canonical)
            description = _clean(item.get("description") or item.get("subtitle") or "")
            href_raw = item.get("href") or item.get("link") or item.get("url") or ""
            href = _safe_public_url(href_raw, allow_http=True) or "#"

            cards.append(
                {
                    "tag": label,
                    "title": title,
                    "description": description,
                    "href": href,
                    "preview_static": preview_static.replace("\\", "/").lstrip("/"),
                }
            )

    intro_title = _clean(cfg.get("section_title")) if isinstance(cfg, dict) else ""
    if not intro_title:
        intro_title = "Featured Projects"
    intro_sub = _clean(cfg.get("section_subtitle")) if isinstance(cfg, dict) else ""
    if not intro_sub:
        intro_sub = "Browse our portfolio of successful website projects"

    return {
        "featured_projects_intro_title": intro_title,
        "featured_projects_intro_subtitle": intro_sub,
        "featured_projects_filters": ["All"] + filter_labels,
        "featured_projects_cards": cards,
    }


def _content_creation_portfolio_config_path():
    override = (os.getenv("CONTENT_CREATION_PORTFOLIO_JSON") or "").strip()
    if override:
        p = Path(override)
        return str(p if p.is_absolute() else Path(app.root_path) / p)
    return str(Path(app.root_path) / "data" / "content_creation_portfolio.json")


def load_content_creation_portfolio_config():
    """Load data/content_creation_portfolio.json (or CONTENT_CREATION_PORTFOLIO_JSON)."""
    path = _content_creation_portfolio_config_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {}


def build_content_creation_portfolio_context(cfg):
    """
    Videography portfolio: category filter tabs + YouTube embeds (same fields as
    data/real_estate_featured_videos.json).

    **categories** — ``{ "label", "items" }`` where each item is a URL string or
    ``{ "url", "title", "meta", "badge" }``. Tab filter uses ``label``; omit title/meta/badge
    or use ``null`` for defaults; ``""`` hides that line. Per-item ``badge`` overrides the
    pill; if unset, defaults then category ``label`` are used.

    **videos** (optional flat list) — same shape as real-estate ``videos``; grouped into tabs
    by each row's ``badge`` (or ``Uncategorized``). Ignored if ``categories`` is non-empty.
    """
    fallback_badge = "Videography"
    fallback_meta = ""
    defaults_dict = cfg.get("defaults") if isinstance(cfg, dict) else {}
    if not isinstance(defaults_dict, dict):
        defaults_dict = {}

    categories = cfg.get("categories") if isinstance(cfg, dict) else None
    if not isinstance(categories, list):
        categories = []

    cards = []
    filter_labels = []
    seen_cat = set()

    def add_card_for_item(raw_item, category_label):
        norm = _normalize_youtube_showcase_entry(raw_item)
        card = _youtube_showcase_card(
            norm,
            defaults_dict,
            filter_tag=category_label,
            card_index=len(cards) + 1,
            fallback_badge=fallback_badge,
            fallback_meta=fallback_meta,
            numbered_title_prefix=f"{category_label} showcase",
            iframe_fallback=f"{category_label} video",
        )
        if card:
            cards.append(card)

    if categories:
        for cat in categories:
            if not isinstance(cat, dict):
                continue
            label = _clean(cat.get("label") or cat.get("name") or cat.get("tag") or "")
            if not label:
                continue
            if label not in seen_cat:
                seen_cat.add(label)
                filter_labels.append(label)

            items = cat.get("items") or cat.get("videos") or []
            if not isinstance(items, list):
                items = []
            for raw_item in items:
                add_card_for_item(raw_item, label)
    else:
        flat = cfg.get("videos") if isinstance(cfg, dict) else None
        if isinstance(flat, list):
            groups = {}
            order = []
            for raw_item in flat:
                norm = _normalize_youtube_showcase_entry(raw_item)
                if not norm or not norm["url"]:
                    continue
                fd = norm["raw_fields"]
                b_st, b_txt = _re_field_state(fd, "badge", "label", "tag")
                if b_st == "text" and b_txt:
                    group_label = b_txt
                elif b_st == "empty":
                    group_label = "Uncategorized"
                else:
                    g_b = _re_global_default(defaults_dict, "badge")
                    group_label = g_b if g_b is not None else "Uncategorized"
                if group_label not in groups:
                    groups[group_label] = []
                    order.append(group_label)
                groups[group_label].append(raw_item)
            for label in order:
                filter_labels.append(label)
                for raw_item in groups[label]:
                    add_card_for_item(raw_item, label)

    intro_title = _clean(cfg.get("section_title")) if isinstance(cfg, dict) else ""
    if not intro_title:
        intro_title = "Our Portfolio"
    intro_sub = _clean(cfg.get("section_subtitle")) if isinstance(cfg, dict) else ""
    if not intro_sub:
        intro_sub = "Explore content built across industries, crafted to engage and convert."

    return {
        "cc_portfolio_intro_title": intro_title,
        "cc_portfolio_intro_subtitle": intro_sub,
        "cc_portfolio_filters": ["All"] + filter_labels,
        "cc_portfolio_cards": cards,
    }


def _content_creation_page_context(**extra):
    return {
        **build_content_creation_portfolio_context(load_content_creation_portfolio_config()),
        **extra,
    }


def _resolve_tour_preview(preview_val, gif_set, static_rel, index, defaults_cycle, gif_sorted):
    """
    preview / image / gif field:
    - https URL → still image
    - .gif basename (must exist under the virtual tour static folder) → GIF preview
    If a ``.gif`` basename was given but no matching file exists, fall back to the default
    still image for that slot (do not silently substitute another GIF).
    If preview is empty and gif_sorted is non-empty → use GIFs in sorted order (cycles).
    Otherwise → default still image from built-in samples.
    """
    preview_val = (preview_val or "").strip()
    rel_base = (static_rel or "").replace("\\", "/").strip("/")
    if preview_val:
        low = preview_val.lower()
        if low.startswith("https://") or low.startswith("http://"):
            return False, "", _safe_public_url(preview_val, allow_http=True)
        name = preview_val.split("/")[-1].strip()
        canonical = _gif_basename_on_disk(name, gif_set)
        if canonical:
            return True, f"{rel_base}/{canonical}", ""
        if name.lower().endswith(".gif"):
            fb = defaults_cycle[index % len(defaults_cycle)]
            return False, "", _safe_public_url(fb["image"], allow_http=True)
    if gif_sorted:
        fn = gif_sorted[index % len(gif_sorted)]
        if fn in gif_set:
            return True, f"{rel_base}/{fn}", ""
    fb = defaults_cycle[index % len(defaults_cycle)]
    return False, "", _safe_public_url(fb["image"], allow_http=True)


def virtual_tour_cards_for_page(cfg, gif_filenames, static_rel):
    """
    One list for the /work/virtual-tours sample grid.

    Preferred: a ``tours`` array in data/virtual_tours.json. Each row is one card.

    **Title** — set ``"title"`` on that row (shown exactly as written).

    **Category / link** — ``"category"`` (or ``type``), ``"url"`` (or ``tour_url`` /
    ``link``): HTTPS tour viewer links.

    **Which GIF** — pick one approach:
    1. **Manual (recommended):** set ``"gif_file"`` (preferred) or ``"gif"``, ``"file"``,
       ``"filename"``, or ``"preview"`` / ``"image"`` when that value is a ``.gif`` basename
       only, e.g. ``"nairobi-penthouse.gif"``. GIF keys are read before ``preview``/``image``
       so a still image URL can live in ``image`` while ``gif_file`` pins the GIF.
    2. **Automatic:** omit those fields. GIFs are taken in **alphabetical filename order**
       (sorted); row 0 → 1st GIF, row 1 → 2nd GIF, … If there are more rows than GIFs,
       the list wraps (same GIF can repeat).

    **Tour link** — ``"url"`` (or ``tour_url`` / ``link``): HTTPS Matterport/Kuula/etc.

    Optional: ``category``, ``rooms``. Optional ``use_title_case``: true to normalize title/category.

    If ``tours`` is missing or empty:
      - If you have GIF files in the virtual tour folder, one card per GIF is built automatically
        (title from filename unless ``gif_titles`` maps filename → title; URL from ``gif_tour_links``).
      - Otherwise the built-in three sample image cards are used.
    """
    gif_set = set(gif_filenames or [])
    gif_sorted = sorted(gif_filenames) if gif_filenames else []
    rel = (static_rel or "").replace("\\", "/").strip("/")
    defaults = DEFAULT_VIRTUAL_TOUR_SAMPLES

    rows = cfg.get("tours") if isinstance(cfg, dict) else None
    if isinstance(rows, list) and rows:
        out = []
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            title = str(row.get("title") or "").strip()
            if not title:
                continue
            if row.get("use_title_case"):
                title = _title_case_phrase(title)
            url = _safe_tour_url(row.get("url") or row.get("tour_url") or row.get("link") or "")
            category = str(row.get("category") or row.get("type") or "").strip()
            rooms = str(row.get("rooms") or "").strip()
            if row.get("use_title_case"):
                category = _title_case_phrase(category) if category else ""
            prev = (
                row.get("gif_file")
                or row.get("gif")
                or row.get("file")
                or row.get("filename")
                or row.get("preview")
                or row.get("image")
                or ""
            )
            is_gif, p_static, p_img = _resolve_tour_preview(
                prev, gif_set, rel, i, defaults, gif_sorted
            )
            out.append(
                _virtual_tour_card(
                    title=title,
                    tour_url=url,
                    category=category,
                    rooms=rooms,
                    preview_is_gif=is_gif,
                    preview_static=p_static,
                    preview_image_url=p_img,
                )
            )
        return out if out else _virtual_tour_cards_from_defaults()

    legacy = cfg.get("sample_tours") if isinstance(cfg, dict) else None
    if isinstance(legacy, list) and legacy:
        out = []
        for i, row in enumerate(legacy):
            if not isinstance(row, dict):
                continue
            title = str(row.get("title") or "").strip()
            image = _safe_public_url(str(row.get("image") or "").strip(), allow_http=True)
            if not title or not image:
                continue
            if row.get("use_title_case"):
                title = _title_case_phrase(title)
            cat = str(row.get("category") or row.get("type") or "").strip()
            if row.get("use_title_case"):
                cat = _title_case_phrase(cat) if cat else ""
            out.append(
                _virtual_tour_card(
                    title=title,
                    tour_url=_safe_tour_url(row.get("tour_url") or row.get("url") or row.get("link") or ""),
                    category=cat,
                    rooms=str(row.get("rooms") or "").strip(),
                    preview_is_gif=False,
                    preview_static="",
                    preview_image_url=image,
                )
            )
        if out:
            return out

    if gif_filenames:
        links = cfg.get("gif_tour_links") if isinstance(cfg, dict) else {}
        titles_map = cfg.get("gif_titles") if isinstance(cfg, dict) else {}
        if not isinstance(links, dict):
            links = {}
        if not isinstance(titles_map, dict):
            titles_map = {}
        t_lower = {str(k).lower(): v for k, v in titles_map.items()}
        out = []
        for fname in gif_filenames:
            link_title, link_url = _gif_map_lookup(links, fname)
            raw_t = titles_map.get(fname) or titles_map.get(fname.lower()) or t_lower.get(
                str(fname).lower()
            )
            if isinstance(raw_t, str):
                t_override = raw_t.strip()
            else:
                t_override = ""
            title = (t_override or link_title or _default_gif_title_from_filename(fname)).strip()
            out.append(
                _virtual_tour_card(
                    title=title,
                    tour_url=link_url,
                    category="",
                    rooms="",
                    preview_is_gif=True,
                    preview_static=f"{rel}/{fname}",
                    preview_image_url="",
                )
            )
        return out

    return _virtual_tour_cards_from_defaults()


GOOGLE_REVIEWS_EMBED_SRC = _safe_public_url(os.getenv("GOOGLE_REVIEWS_EMBED_SRC"))
GOOGLE_BUSINESS_REVIEWS_URL = _safe_public_url(
    os.getenv("GOOGLE_BUSINESS_REVIEWS_URL"), allow_http=True
)
try:
    GOOGLE_REVIEWS_EMBED_HEIGHT = max(
        280, min(1400, int(os.getenv("GOOGLE_REVIEWS_EMBED_HEIGHT", "520")))
    )
except ValueError:
    GOOGLE_REVIEWS_EMBED_HEIGHT = 520

# Google Places API (New) — server-side place reviews for the reviews slider.
# Create an API key with Places API enabled, billing on, and restrict the key (HTTP referrer / IP).
# Find Place ID: Google Maps > your business > Share > copy link, or use Google's Place ID finder.
GOOGLE_PLACES_API_KEY = (os.getenv("GOOGLE_PLACES_API_KEY") or "").strip()
_GOOGLE_PLACE_ID_RAW = (os.getenv("GOOGLE_PLACE_ID") or "").strip()
if _GOOGLE_PLACE_ID_RAW.startswith("places/"):
    GOOGLE_PLACE_ID = _GOOGLE_PLACE_ID_RAW[len("places/"):]
else:
    GOOGLE_PLACE_ID = _GOOGLE_PLACE_ID_RAW
try:
    GOOGLE_PLACES_REVIEWS_CACHE_SECONDS = max(
        120, min(86400, int(os.getenv("GOOGLE_PLACES_REVIEWS_CACHE_SECONDS", "3600")))
    )
except ValueError:
    GOOGLE_PLACES_REVIEWS_CACHE_SECONDS = 3600
try:
    GOOGLE_REVIEWS_MAX_DISPLAY = max(0, int(os.getenv("GOOGLE_REVIEWS_MAX_DISPLAY", "0")))
except ValueError:
    GOOGLE_REVIEWS_MAX_DISPLAY = 0
try:
    GOOGLE_REVIEWS_GRID_COLUMNS = max(1, min(6, int(os.getenv("GOOGLE_REVIEWS_GRID_COLUMNS", "3"))))
except ValueError:
    GOOGLE_REVIEWS_GRID_COLUMNS = 3

_PLACE_REVIEWS_CACHE = {
    "expires_monotonic": 0.0,
    "api_reviews": (),
    "google_maps_uri": "",
    "initialized": False,
    "last_error": "",
    "last_fetched_at": None,
}


def _google_reviews_json_path():
    override = (os.getenv("GOOGLE_REVIEWS_JSON") or "").strip()
    if override:
        return override if os.path.isabs(override) else str(Path(app.root_path) / override)
    return str(Path(app.root_path) / "data" / "google_reviews.json")


def _normalize_google_review_row(row):
    """Normalize one review from Places API or data/google_reviews.json."""
    if not isinstance(row, dict):
        return None
    text = (row.get("text") or row.get("review") or "").strip()
    if not text:
        return None
    try:
        rating = float(row.get("rating") or row.get("stars") or 5)
    except (TypeError, ValueError):
        rating = 5.0
    if not rating:
        rating = 5.0
    rating = max(1.0, min(5.0, rating))
    stars = int(max(1, min(5, round(rating + 1e-6))))
    photo = (row.get("author_photo") or row.get("photo") or "").strip()
    if photo and not photo.lower().startswith("https://"):
        photo = ""
    maps_uri = (row.get("review_maps_uri") or row.get("maps_uri") or row.get("url") or "").strip()
    return {
        "text": text,
        "rating": rating,
        "stars": stars,
        "author": (row.get("author") or row.get("name") or "Google reviewer").strip()
        or "Google reviewer",
        "author_photo": photo,
        "relative_time": (row.get("relative_time") or row.get("time") or "").strip(),
        "review_maps_uri": maps_uri,
    }


def load_google_reviews_json():
    """Extra reviews from JSON (Places API returns at most 5 per request)."""
    path = _google_reviews_json_path()
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return []
    rows = data.get("reviews") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        norm = _normalize_google_review_row(row)
        if norm:
            out.append(norm)
    return out


def _review_dedupe_key(review):
    author = (review.get("author") or "").strip().lower()
    text = (review.get("text") or "").strip().lower()[:100]
    return f"{author}|{text}"


def _google_reviews_active_columns(review_count):
    """Grid columns on desktop: fill the row when fewer than max (e.g. 3 reviews → 3 cols)."""
    max_cols = GOOGLE_REVIEWS_GRID_COLUMNS
    if review_count <= 0:
        return max_cols
    return min(review_count, max_cols)


def _merge_google_reviews(api_reviews, json_reviews):
    """API reviews first, then JSON extras (skip duplicates)."""
    seen = set()
    merged = []
    for review in list(api_reviews or []) + list(json_reviews or []):
        key = _review_dedupe_key(review)
        if key in seen:
            continue
        seen.add(key)
        merged.append(review)
    if GOOGLE_REVIEWS_MAX_DISPLAY > 0:
        return merged[:GOOGLE_REVIEWS_MAX_DISPLAY]
    return merged


def clear_google_place_reviews_cache():
    """Force the next template load to call Places API again."""
    _PLACE_REVIEWS_CACHE["initialized"] = False
    _PLACE_REVIEWS_CACHE["expires_monotonic"] = 0.0


def _google_reviews_config_ok():
    key = GOOGLE_PLACES_API_KEY or ""
    pid = GOOGLE_PLACE_ID or ""
    if not key or not pid:
        return False
    placeholders = (
        "your_server_key",
        "your_place_id",
        "ChIJ...",
        "ChIJ...your_place_id...",
    )
    if key in placeholders:
        return False
    if "your_place" in pid.lower() or pid.endswith("..."):
        return False
    return True


def get_google_reviews_debug_status(*, refresh=False):
    """Admin diagnostics (no API key in response)."""
    if refresh:
        clear_google_place_reviews_cache()

    status = {
        "api_key_set": bool(GOOGLE_PLACES_API_KEY),
        "api_key_configured": _google_reviews_config_ok(),
        "place_id_set": bool(GOOGLE_PLACE_ID),
        "place_id_preview": (
            (GOOGLE_PLACE_ID[:8] + "…" + GOOGLE_PLACE_ID[-4:])
            if len(GOOGLE_PLACE_ID) > 16
            else (GOOGLE_PLACE_ID or "—")
        ),
        "embed_src_set": bool(GOOGLE_REVIEWS_EMBED_SRC),
        "business_url_set": bool(GOOGLE_BUSINESS_REVIEWS_URL),
        "cache_seconds": GOOGLE_PLACES_REVIEWS_CACHE_SECONDS,
        "cache_active": False,
        "cache_expires_in_sec": 0,
        "review_count": 0,
        "maps_listing_uri": "",
        "last_error": _PLACE_REVIEWS_CACHE.get("last_error") or "",
        "reviews_preview": [],
        "using_placeholder_reviews": False,
        "api_review_count": 0,
        "json_review_count": 0,
        "max_display": GOOGLE_REVIEWS_MAX_DISPLAY or "unlimited",
        "json_path": _google_reviews_json_path(),
    }

    now = time.monotonic()
    if (
        _PLACE_REVIEWS_CACHE["initialized"]
        and now < _PLACE_REVIEWS_CACHE["expires_monotonic"]
    ):
        status["cache_active"] = True
        status["cache_expires_in_sec"] = int(
            _PLACE_REVIEWS_CACHE["expires_monotonic"] - now
        )

    reviews, listing_uri = get_google_place_reviews_for_template()
    status["review_count"] = len(reviews)
    status["api_review_count"] = len(_PLACE_REVIEWS_CACHE.get("api_reviews") or ())
    status["json_review_count"] = len(load_google_reviews_json())
    status["maps_listing_uri"] = listing_uri or ""
    status["last_error"] = _PLACE_REVIEWS_CACHE.get("last_error") or ""
    if _PLACE_REVIEWS_CACHE.get("last_fetched_at"):
        status["last_fetched_at"] = _PLACE_REVIEWS_CACHE["last_fetched_at"].isoformat()

    if reviews:
        status["reviews_preview"] = [
            {
                "author": r.get("author", ""),
                "stars": r.get("stars", 0),
                "snippet": (r.get("text") or "")[:120],
            }
            for r in reviews[:12]
        ]
    else:
        status["using_placeholder_reviews"] = not _google_reviews_config_ok() or bool(
            status["last_error"]
        )

    return status


def _fetch_google_place_reviews_from_api():
    """
    Call Places API (New) Place Details for up to 5 reviews.
    https://developers.google.com/maps/documentation/places/web-service/place-details
    """
    if not GOOGLE_PLACES_API_KEY or not GOOGLE_PLACE_ID:
        return [], ""

    encoded_id = urllib.parse.quote(GOOGLE_PLACE_ID, safe="")
    url = f"https://places.googleapis.com/v1/places/{encoded_id}"
    field_mask = "reviews,googleMapsUri,rating,userRatingCount"
    req = urllib.request.Request(
        url,
        headers={
            "X-Goog-Api-Key": GOOGLE_PLACES_API_KEY,
            "X-Goog-FieldMask": field_mask,
            "Accept": "application/json",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    data = json.loads(raw)
    listing_uri = (data.get("googleMapsUri") or "").strip()

    out = []
    for rv in data.get("reviews") or []:
        text_obj = rv.get("text") or rv.get("originalText") or {}
        text = (text_obj.get("text") or "").strip()
        if not text:
            continue
        auth = rv.get("authorAttribution") or {}
        norm = _normalize_google_review_row(
            {
                "text": text,
                "rating": rv.get("rating"),
                "author": auth.get("displayName"),
                "author_photo": auth.get("photoUri"),
                "relative_time": rv.get("relativePublishTimeDescription"),
                "review_maps_uri": rv.get("googleMapsUri"),
            }
        )
        if norm:
            out.append(norm)
    return out, listing_uri


def _finalize_google_reviews_for_display(api_reviews, listing_uri):
    merged = _merge_google_reviews(api_reviews, load_google_reviews_json())
    return merged, listing_uri or GOOGLE_BUSINESS_REVIEWS_URL


def get_google_place_reviews_for_template():
    """
    Cached (per-process) reviews for templates. Returns (list[dict], google_maps_listing_uri).
    Places API supplies up to 5; add more via data/google_reviews.json (GOOGLE_REVIEWS_JSON).
    """
    json_only = load_google_reviews_json()
    maps_fallback = GOOGLE_BUSINESS_REVIEWS_URL

    if not _google_reviews_config_ok():
        if json_only:
            return _merge_google_reviews([], json_only), maps_fallback
        return [], maps_fallback

    now = time.monotonic()
    if (
        _PLACE_REVIEWS_CACHE["initialized"]
        and now < _PLACE_REVIEWS_CACHE["expires_monotonic"]
    ):
        reviews, listing_uri = _finalize_google_reviews_for_display(
            list(_PLACE_REVIEWS_CACHE["api_reviews"]),
            _PLACE_REVIEWS_CACHE["google_maps_uri"],
        )
        return reviews, listing_uri

    try:
        api_reviews, listing_uri = _fetch_google_place_reviews_from_api()
        _PLACE_REVIEWS_CACHE["api_reviews"] = tuple(api_reviews)
        reviews, listing_uri = _finalize_google_reviews_for_display(api_reviews, listing_uri)
        _PLACE_REVIEWS_CACHE["google_maps_uri"] = listing_uri
        _PLACE_REVIEWS_CACHE["expires_monotonic"] = now + float(
            GOOGLE_PLACES_REVIEWS_CACHE_SECONDS
        )
        _PLACE_REVIEWS_CACHE["initialized"] = True
        _PLACE_REVIEWS_CACHE["last_error"] = ""
        _PLACE_REVIEWS_CACHE["last_fetched_at"] = datetime.now(timezone.utc)
        return reviews, listing_uri
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError, json.JSONDecodeError, KeyError) as exc:
        _PLACE_REVIEWS_CACHE["initialized"] = True
        _PLACE_REVIEWS_CACHE["expires_monotonic"] = now + 300.0
        _PLACE_REVIEWS_CACHE["last_error"] = str(exc)
        if json_only:
            return _finalize_google_reviews_for_display([], maps_fallback)
        reviews, listing_uri = _finalize_google_reviews_for_display(
            list(_PLACE_REVIEWS_CACHE.get("api_reviews") or ()),
            _PLACE_REVIEWS_CACHE.get("google_maps_uri") or maps_fallback,
        )
        return reviews, listing_uri


# Optional per-form Google Ads conversion labels (label only, not the AW prefix)
ADS_LABEL_CONTACT = (os.getenv("GOOGLE_ADS_LABEL_CONTACT") or "").strip()
ADS_LABEL_REAL_ESTATE = (os.getenv("GOOGLE_ADS_LABEL_REAL_ESTATE") or "").strip()
ADS_LABEL_VIRTUAL_TOURS = (os.getenv("GOOGLE_ADS_LABEL_VIRTUAL_TOURS") or "").strip()
ADS_LABEL_DIGITAL_MARKETING = (os.getenv("GOOGLE_ADS_LABEL_DIGITAL_MARKETING") or "").strip()
ADS_LABEL_CONTENT_CREATION = (os.getenv("GOOGLE_ADS_LABEL_CONTENT_CREATION") or "").strip()

FORM_ADS_LABELS = {
    "contact": ADS_LABEL_CONTACT,
    "real_estate": ADS_LABEL_REAL_ESTATE,
    "virtual_tours": ADS_LABEL_VIRTUAL_TOURS,
    "digital_marketing": ADS_LABEL_DIGITAL_MARKETING,
    "content_creation": ADS_LABEL_CONTENT_CREATION,
}

ADMIN_USERNAME = (os.getenv("ADMIN_USERNAME") or "admin").strip()
ADMIN_PASSWORD = (os.getenv("ADMIN_PASSWORD") or "").strip()
ADMIN_PASSWORD_HASH = (os.getenv("ADMIN_PASSWORD_HASH") or "").strip()
TINYMCE_API_KEY = (os.getenv("TINYMCE_API_KEY") or "").strip()
BLOG_UPLOAD_STATIC_DIR = (os.getenv("BLOG_UPLOAD_STATIC_DIR") or "img/blog").replace("\\", "/").strip("/")
_BLOG_UPLOAD_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
ADMIN_PASSWORD_RESET_HOURS = max(1, int(os.getenv("ADMIN_PASSWORD_RESET_HOURS", "24") or 24))
DEFAULT_OG_IMAGE = (os.getenv("DEFAULT_OG_IMAGE") or "").strip()

ADMIN_ROLE_SUPER = "superadmin"
ADMIN_ROLE_BLOG = "blog"
ADMIN_ROLE_LEADS = "leads"
ADMIN_ROLES = (ADMIN_ROLE_SUPER, ADMIN_ROLE_BLOG, ADMIN_ROLE_LEADS)
ADMIN_ROLE_LABELS = {
    ADMIN_ROLE_SUPER: "Super admin (full access)",
    ADMIN_ROLE_BLOG: "Blog editor only",
    ADMIN_ROLE_LEADS: "Leads manager only",
}
SHARED_ADMIN_ENDPOINTS = frozenset(
    {
        "admin_dashboard",
        "admin_logout",
        "admin_change_password",
    }
)
BLOG_ADMIN_ENDPOINTS = frozenset(
    {
        "admin_blog",
        "admin_blog_new",
        "admin_blog_edit",
        "admin_blog_delete",
        "admin_blog_categories",
        "admin_blog_upload_image",
    }
)
# Public auth endpoints (no login required)
PUBLIC_ADMIN_AUTH_ENDPOINTS = frozenset(
    {
        "admin_login",
        "admin_forgot_password",
        "admin_reset_password",
    }
)
LEADS_ADMIN_ENDPOINTS = frozenset(
    {
        "admin_leads",
        "admin_lead_detail",
    }
)
SUPERADMIN_ONLY_ENDPOINTS = frozenset(
    {
        "admin_users",
        "admin_user_new",
        "admin_user_edit",
        "admin_user_reset_password",
        "admin_seo",
        "admin_seo_new",
        "admin_seo_edit",
        "admin_seo_seed",
        "admin_redirects",
        "admin_redirect_new",
        "admin_redirect_edit",
        "admin_redirects_import_json",
        "admin_google_reviews",
    }
)


class Lead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    form_type = db.Column(db.String(60), nullable=False, index=True)
    name = db.Column(db.String(180), nullable=False, default="")
    email = db.Column(db.String(220), nullable=False, default="")
    phone = db.Column(db.String(60), nullable=False, default="")
    company = db.Column(db.String(180), nullable=False, default="")
    service = db.Column(db.String(180), nullable=False, default="")
    message = db.Column(db.Text, nullable=False, default="")
    source_path = db.Column(db.String(255), nullable=False, default="")
    status = db.Column(db.String(32), nullable=False, default="new", index=True)
    notes = db.Column(db.Text, nullable=False, default="")
    payload_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class BlogCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class BlogPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(220), nullable=False)
    slug = db.Column(db.String(240), unique=True, nullable=False, index=True)
    excerpt = db.Column(db.Text, nullable=False, default="")
    content = db.Column(db.Text, nullable=False, default="")
    featured_image = db.Column(db.String(500), nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("blog_category.id"), nullable=True)
    category = db.relationship("BlogCategory", backref=db.backref("posts", lazy=True))
    seo_title = db.Column(db.String(255), nullable=False, default="")
    seo_description = db.Column(db.String(300), nullable=False, default="")
    seo_keywords = db.Column(db.String(255), nullable=False, default="")
    canonical_url = db.Column(db.String(500), nullable=False, default="")
    published_at = db.Column(db.DateTime, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


def _published_blog_posts_query():
    """Newest first; drafts without published_at sort last (MySQL/MariaDB-safe)."""
    return BlogPost.query.filter_by(status="published").order_by(
        BlogPost.published_at.is_(None),
        BlogPost.published_at.desc(),
        BlogPost.created_at.desc(),
    )


class PageSeo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    path = db.Column(db.String(255), unique=True, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False, default="")
    description = db.Column(db.String(320), nullable=False, default="")
    canonical_url = db.Column(db.String(500), nullable=False, default="")
    og_title = db.Column(db.String(255), nullable=False, default="")
    og_description = db.Column(db.String(320), nullable=False, default="")
    og_image = db.Column(db.String(500), nullable=False, default="")
    noindex = db.Column(db.Boolean, nullable=False, default=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class LegacyRedirect(db.Model):
    """301 redirects managed in admin (old URL → new path)."""
    id = db.Column(db.Integer, primary_key=True)
    from_path = db.Column(db.String(255), unique=True, nullable=False, index=True)
    to_path = db.Column(db.String(500), nullable=False, default="")
    note = db.Column(db.String(255), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class AdminUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(220), nullable=False, default="")
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ADMIN_ROLE_BLOG, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    reset_token = db.Column(db.String(120), nullable=False, default="")
    reset_token_expires = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def role_label(self):
        return ADMIN_ROLE_LABELS.get(self.role, self.role)


def _clean(value):
    return (value or "").strip()


def _looks_like_email(value):
    value = _clean(value)
    return "@" in value and "." in value.split("@")[-1]


def _slugify(value):
    normalized = "".join(ch.lower() if ch.isalnum() else "-" for ch in (value or ""))
    while "--" in normalized:
        normalized = normalized.replace("--", "-")
    return normalized.strip("-") or "post"


def _get_admin_user():
    user_id = session.get("admin_user_id")
    if user_id:
        user = AdminUser.query.get(user_id)
        if user and user.is_active:
            return user
    legacy_name = session.get("admin_user")
    if legacy_name:
        user = AdminUser.query.filter_by(username=legacy_name, is_active=True).first()
        if user:
            session["admin_user_id"] = user.id
            session.pop("admin_user", None)
            return user
    return None


def _current_admin():
    user = _get_admin_user()
    return user.username if user else ""


def _current_admin_role():
    user = _get_admin_user()
    return user.role if user else ""


def _is_admin_authenticated():
    return _get_admin_user() is not None


def _admin_can_access_endpoint(role, endpoint):
    if not endpoint:
        return True
    if role == ADMIN_ROLE_SUPER:
        return True
    if endpoint in SUPERADMIN_ONLY_ENDPOINTS:
        return False
    if role == ADMIN_ROLE_BLOG:
        return endpoint in BLOG_ADMIN_ENDPOINTS or endpoint in SHARED_ADMIN_ENDPOINTS
    if role == ADMIN_ROLE_LEADS:
        return endpoint in LEADS_ADMIN_ENDPOINTS or endpoint in SHARED_ADMIN_ENDPOINTS
    return False


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = _get_admin_user()
        if not user:
            return redirect(url_for("admin_login", next=request.path))
        endpoint = request.endpoint or ""
        if not _admin_can_access_endpoint(user.role, endpoint):
            flash("You do not have permission to access that page.", "error")
            return redirect(url_for("admin_dashboard"))
        return view_func(*args, **kwargs)

    return wrapped


def superadmin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = _get_admin_user()
        if not user:
            return redirect(url_for("admin_login", next=request.path))
        if user.role != ADMIN_ROLE_SUPER:
            flash("Super admin access required.", "error")
            return redirect(url_for("admin_dashboard"))
        return view_func(*args, **kwargs)

    return wrapped


def _verify_admin_password(user, raw_password):
    raw_password = raw_password or ""
    if not user:
        return False
    return check_password_hash(user.password_hash, raw_password)


def _set_admin_password(user, raw_password):
    user.password_hash = generate_password_hash(raw_password)
    user.reset_token = ""
    user.reset_token_expires = None


def seed_admin_users_from_env():
    """Create initial superadmin from .env when no users exist."""
    if AdminUser.query.count() > 0:
        return 0
    password = ADMIN_PASSWORD
    if ADMIN_PASSWORD_HASH:
        pwd_hash = ADMIN_PASSWORD_HASH
    elif password:
        pwd_hash = generate_password_hash(password)
    else:
        pwd_hash = generate_password_hash("changeme")
    email = (os.getenv("ADMIN_EMAIL") or MAIL_TO or "").strip()
    db.session.add(
        AdminUser(
            username=ADMIN_USERNAME,
            email=email,
            password_hash=pwd_hash,
            role=ADMIN_ROLE_SUPER,
            is_active=True,
        )
    )
    db.session.commit()
    return 1


def _blog_upload_dir():
    base = _static_root() / BLOG_UPLOAD_STATIC_DIR.replace("/", os.sep)
    base.mkdir(parents=True, exist_ok=True)
    return base


def _save_blog_image(upload):
    if not upload or not getattr(upload, "filename", None):
        return ""
    raw = secure_filename(upload.filename)
    if not raw or "." not in raw:
        return ""
    ext = "." + raw.rsplit(".", 1)[-1].lower()
    if ext not in _BLOG_UPLOAD_SUFFIXES:
        return ""
    stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    token = secrets.token_hex(4)
    name = f"{stamp}-{token}{ext}"
    dest = _blog_upload_dir() / name
    upload.save(dest)
    return f"{BLOG_UPLOAD_STATIC_DIR}/{name}"


def _send_password_reset_email(user, reset_url):
    subject = "[AfriPixel] Reset your admin password"
    text = "\n".join(
        [
            f"Hi {user.username},",
            "",
            "We received a request to reset your AfriPixel admin password.",
            f"Open this link (valid {ADMIN_PASSWORD_RESET_HOURS} hours):",
            reset_url,
            "",
            "If you did not request this, ignore this email.",
            "",
            "AfriPixel Pinnacle Solutions",
        ]
    )
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = MAIL_FROM
    message["To"] = user.email or MAIL_TO
    message.set_content(text)
    _send_email_message(message)


def _build_post_slug(title, post_id=None):
    base = _slugify(title)
    candidate = base
    i = 2
    while True:
        q = BlogPost.query.filter_by(slug=candidate)
        if post_id:
            q = q.filter(BlogPost.id != post_id)
        if not q.first():
            return candidate
        candidate = f"{base}-{i}"
        i += 1


# Keys to omit from lead emails / stored payload (anti-spam honeypots, etc.).
_LEAD_FORM_SKIP_KEYS = frozenset()

_FORM_NOTIFICATION_VALUE_MAX_LEN = 8000


def _truncate_notification_value(value, max_len=_FORM_NOTIFICATION_VALUE_MAX_LEN):
    s = value or ""
    if len(s) <= max_len:
        return s
    return s[: max(0, max_len - 18)] + "… [truncated]"


def _serialize_form_data(form_data):
    """JSON-serializable snapshot of a werkzeug form (all keys; multi-value safe)."""
    payload = {}
    for key in form_data.keys():
        if key in _LEAD_FORM_SKIP_KEYS:
            continue
        values = form_data.getlist(key)
        if len(values) == 1:
            payload[key] = _clean(values[0])
        else:
            payload[key] = [_clean(v) for v in values]
    return payload


def _humanize_form_field_key(key):
    """Best-effort label for email tables (``propertyType`` → Property Type)."""
    raw = str(key or "").strip()
    if not raw:
        return ""
    s = raw.replace("_", " ")
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    return " ".join(s.split()).title()


def _notification_fields_from_form(form):
    """
    (label, value) rows for staff notification emails — one row per submitted field,
    in form field order, so unique form fields on each page are all included.
    """
    rows = []
    for key in form.keys():
        if key in _LEAD_FORM_SKIP_KEYS:
            continue
        label = _humanize_form_field_key(key) or key
        values = form.getlist(key)
        if len(values) == 1:
            value = _truncate_notification_value(_clean(values[0]))
        else:
            parts = [_truncate_notification_value(_clean(v)) for v in values if _clean(v)]
            value = "; ".join(parts)
        rows.append((label, value))
    return rows


def _record_lead(form_type, source_path, form_data):
    payload = _serialize_form_data(form_data)
    lead = Lead(
        form_type=form_type,
        name=_clean(form_data.get("name") or form_data.get("fullName")),
        email=_clean(form_data.get("email")),
        phone=_clean(form_data.get("phone")),
        company=_clean(form_data.get("company")),
        service=_clean(form_data.get("service") or form_data.get("propertyType") or form_data.get("business")),
        message=_clean(form_data.get("message") or form_data.get("channels") or form_data.get("location")),
        source_path=source_path,
        payload_json=dumps(payload, ensure_ascii=False),
    )
    db.session.add(lead)
    db.session.commit()


def _normalize_path(path):
    p = (path or "").strip()
    if not p:
        return "/"
    if not p.startswith("/"):
        p = f"/{p}"
    if len(p) > 1 and p.endswith("/"):
        p = p.rstrip("/")
    return p


def _strip_site_base_path(path):
    """PATH_INFO without SITE_BASE_PATH prefix (e.g. /afripixel/blog → /blog)."""
    p = path or "/"
    base = (app.config.get("SITE_BASE_PATH") or "").rstrip("/")
    if base and (p == base or p.startswith(f"{base}/")):
        p = p[len(base) :] or "/"
    return _normalize_path(p)


def _current_request_path():
    return _strip_site_base_path(request.path)


def resolve_media_url(value):
    """Turn stored upload paths or /static/ URLs into working asset URLs."""
    raw = (value or "").strip()
    if not raw:
        return ""
    if raw.startswith(("http://", "https://")):
        if "/static/" in raw:
            rel = raw.split("/static/", 1)[-1].split("?", 1)[0].lstrip("/")
            if rel:
                return url_for("static", filename=rel)
        return raw
    if raw.startswith("/static/"):
        return url_for("static", filename=raw[len("/static/") :].lstrip("/"))
    return url_for("static", filename=raw.lstrip("/"))


def normalize_blog_html(html):
    """Fix editor image URLs saved with localhost or /static/ prefixes."""
    text = html or ""
    if not text:
        return ""
    base = (app.config.get("SITE_BASE_PATH") or "").rstrip("/")
    static_web = f"{base}/static/" if base else "/static/"

    def _replace_src(match):
        src = match.group(1)
        fixed = resolve_media_url(src)
        return f'src="{fixed}"' if fixed else match.group(0)

    text = re.sub(r'src=["\']([^"\']+)["\']', _replace_src, text)
    text = re.sub(
        r'https?://[^"\'\s]+/static/([^"\'\s]+)',
        lambda m: resolve_media_url(m.group(1)),
        text,
    )
    return text


@app.template_filter("media_url")
def _media_url_filter(value):
    return resolve_media_url(value)


def _absolute_site_url(path=""):
    base = (app.config.get("SITE_URL") or "").rstrip("/")
    prefix = (app.config.get("SITE_BASE_PATH") or "").rstrip("/")
    rel = _normalize_path(path)
    if rel == "/":
        rel = ""
    if not base:
        return f"{prefix}{rel}" if prefix else rel or "/"
    return f"{base}{prefix}{rel}"


def _page_seo_defaults_path():
    override = (os.getenv("PAGE_SEO_DEFAULTS_JSON") or "").strip()
    if override:
        return override if os.path.isabs(override) else str(Path(app.root_path) / override)
    return str(Path(app.root_path) / "data" / "page_seo_defaults.json")


def _legacy_redirects_json_path():
    override = (os.getenv("LEGACY_REDIRECTS_JSON") or "").strip()
    if override:
        return override if os.path.isabs(override) else str(Path(app.root_path) / override)
    return str(Path(app.root_path) / "data" / "legacy_redirects.json")


def load_page_seo_defaults():
    path = _page_seo_defaults_path()
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        pages = data.get("pages") if isinstance(data, dict) else None
        return pages if isinstance(pages, list) else []
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return []


def get_public_seo_paths():
    """All public paths that should have SEO entries (for admin + seeding)."""
    paths = []
    for row in load_page_seo_defaults():
        if isinstance(row, dict) and row.get("path"):
            paths.append(_normalize_path(row["path"]))
    for study in get_case_studies():
        slug = (study.get("slug") or "").strip()
        if slug:
            paths.append(f"/work/success-stories/{slug}")
    return sorted(set(paths))


def seed_page_seo_entries(*, overwrite=False):
    """Insert default SEO rows from data/page_seo_defaults.json (+ case studies)."""
    created = 0
    updated = 0
    rows = list(load_page_seo_defaults())
    cfg = load_case_studies_config()
    study_rows = cfg.get("studies") if isinstance(cfg.get("studies"), list) else []
    for study in study_rows:
        if not isinstance(study, dict):
            continue
        slug = (study.get("slug") or "").strip()
        if not slug:
            continue
        rows.append(
            {
                "path": f"/work/success-stories/{slug}",
                "title": f"{study.get('title', '')} Case Study | AfriPixel",
                "description": (study.get("excerpt") or "").strip(),
            }
        )
    for row in rows:
        if not isinstance(row, dict):
            continue
        path = _normalize_path(row.get("path"))
        if not path:
            continue
        title = _clean(row.get("title"))
        description = _clean(row.get("description"))
        existing = PageSeo.query.filter_by(path=path).first()
        if existing:
            if overwrite:
                if title:
                    existing.title = title
                if description:
                    existing.description = description
                if not existing.canonical_url:
                    existing.canonical_url = _absolute_site_url(path)
                updated += 1
            continue
        db.session.add(
            PageSeo(
                path=path,
                title=title,
                description=description,
                canonical_url=_absolute_site_url(path),
            )
        )
        created += 1
    db.session.commit()
    return created, updated


def _seo_for_path(path):
    path = _normalize_path(path)
    seo = PageSeo.query.filter_by(path=path).first()
    if seo:
        return {
            "title": seo.title or "",
            "description": seo.description or "",
            "canonical_url": seo.canonical_url or _absolute_site_url(path),
            "og_title": seo.og_title or seo.title or "",
            "og_description": seo.og_description or seo.description or "",
            "og_image": seo.og_image or DEFAULT_OG_IMAGE,
            "noindex": bool(seo.noindex),
        }

    if path.startswith("/work/success-stories/"):
        slug = path.split("/")[-1]
        study = get_case_study_by_slug(slug)
        if study:
            title = f"{study.get('title', '')} Case Study | AfriPixel"
            desc = (study.get("excerpt") or "").strip()
            return {
                "title": title,
                "description": desc,
                "canonical_url": _absolute_site_url(path),
                "og_title": title,
                "og_description": desc,
                "og_image": study.get("hero_image_src") or study.get("card_image_src") or DEFAULT_OG_IMAGE,
                "noindex": False,
            }

    if path.startswith("/blog/") and path != "/blog":
        slug = path.split("/")[-1]
        post = BlogPost.query.filter_by(slug=slug, status="published").first()
        if post:
            title = (post.seo_title or post.title or "").strip()
            if title and "AfriPixel" not in title:
                title = f"{title} | AfriPixel"
            desc = (post.seo_description or post.excerpt or "").strip()
            return {
                "title": title,
                "description": desc,
                "canonical_url": _absolute_site_url(path),
                "og_title": title,
                "og_description": desc,
                "og_image": post.featured_image or DEFAULT_OG_IMAGE,
                "noindex": False,
            }

    return {
        "title": "",
        "description": "",
        "canonical_url": _absolute_site_url(path) if path != "/" else "",
        "og_title": "",
        "og_description": "",
        "og_image": DEFAULT_OG_IMAGE,
        "noindex": False,
    }


def _is_noindex_path(path):
    path = _normalize_path(path)
    seo = PageSeo.query.filter_by(path=path).first()
    return bool(seo and seo.noindex)


_LEGACY_REDIRECT_MAP = {}


def _load_legacy_redirect_map():
    """Build from data/legacy_redirects.json (values are full paths like /about)."""
    out = {}
    path = _legacy_redirects_json_path()
    if not os.path.isfile(path):
        return out
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        redirects = data.get("redirects") if isinstance(data, dict) else data
        if isinstance(redirects, dict):
            for old_path, target in redirects.items():
                old_p = _normalize_path(old_path)
                target_s = (target or "").strip()
                if not old_p or not target_s:
                    continue
                if target_s.startswith("/"):
                    out[old_p] = _normalize_path(target_s)
                else:
                    out[old_p] = target_s
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return out


def _refresh_legacy_redirect_map():
    global _LEGACY_REDIRECT_MAP
    _LEGACY_REDIRECT_MAP = _load_legacy_redirect_map()


def seed_legacy_redirects_from_json():
    """Import JSON redirects into DB when the from_path is not already stored."""
    created = 0
    for old_path, target in _load_legacy_redirect_map().items():
        if LegacyRedirect.query.filter_by(from_path=old_path).first():
            continue
        to_path = target if isinstance(target, str) and target.startswith("/") else ""
        if not to_path and isinstance(target, str):
            try:
                to_path = _normalize_path(url_for(target))
            except RuntimeError:
                continue
        if not to_path:
            continue
        db.session.add(
            LegacyRedirect(from_path=old_path, to_path=to_path, note="Imported from legacy_redirects.json")
        )
        created += 1
    db.session.commit()
    return created


def _smtp_recipient_addresses(message):
    """Envelope recipients for smtplib.sendmail (To + Cc + Bcc)."""
    chunks = []
    for key in ("To", "Cc", "Bcc"):
        chunks.extend(message.get_all(key, []))
    return [addr for _, addr in getaddresses(chunks) if addr]


def _retryable_smtp_failure(exc):
    """True when a fresh SMTP attempt may succeed (timeouts, dropped connections)."""
    if isinstance(exc, (TimeoutError, socket.timeout, BrokenPipeError, ConnectionResetError)):
        return True
    msg = str(exc).lower()
    needles = (
        "timed out",
        "timeout",
        "unexpectedly closed",
        "connection reset",
        "broken pipe",
        "eof occurred",
        "temporarily unavailable",
        "try again",
    )
    return any(n in msg for n in needles)


def _send_email_message(message):
    if not SMTP_PASSWORD:
        print("Email not sent: SMTP_PASSWORD is not configured.")
        _log_email_delivery(
            status="skipped",
            subject=message.get("Subject", ""),
            recipient=message.get("To", ""),
            detail="SMTP_PASSWORD is not configured.",
        )
        return
    to_addrs = _smtp_recipient_addresses(message)
    if not to_addrs:
        print("Email not sent: no recipients on message.")
        _log_email_delivery(
            status="skipped",
            subject=message.get("Subject", ""),
            recipient="",
            detail="No To/Cc/Bcc recipients parsed.",
        )
        return
    for attempt in range(1, SMTP_SEND_MAX_ATTEMPTS + 1):
        try:
            smtp_client = smtplib.SMTP_SSL if SMTP_USE_SSL else smtplib.SMTP
            with smtp_client(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT) as smtp:
                code, text = smtp.ehlo()
                ehlo_raw = text.decode(errors="ignore") if isinstance(text, bytes) else str(text)
                ehlo_response = f"{code} {ehlo_raw.replace(chr(10), ' | ').replace(chr(13), ' ').strip()}"
                tls_info = "not-used"
                if SMTP_USE_TLS and not SMTP_USE_SSL:
                    tls_code, tls_text = smtp.starttls()
                    tls_raw = tls_text.decode(errors="ignore") if isinstance(tls_text, bytes) else str(tls_text)
                    tls_info = f"{tls_code} {tls_raw.replace(chr(10), ' | ').replace(chr(13), ' ').strip()}"
                    smtp.ehlo()
                smtp.login(SMTP_USERNAME, SMTP_PASSWORD)
                refused = smtp.sendmail(
                    from_addr=message["From"],
                    to_addrs=to_addrs,
                    msg=message.as_string(),
                )
                if refused:
                    raise RuntimeError(f"Recipient refused by SMTP server: {refused}")
            log_to = message.get("To", "")
            if message.get("Cc"):
                log_to = f"{log_to} (Cc: {message['Cc']})"
            detail_extra = f"attempts={attempt}" if attempt > 1 else ""
            detail = f"Message accepted by SMTP server. EHLO={ehlo_response}; TLS={tls_info}"
            if detail_extra:
                detail = f"{detail}; {detail_extra}"
            _log_email_delivery(
                status="success",
                subject=message.get("Subject", ""),
                recipient=log_to,
                detail=detail,
            )
            return
        except Exception as exc:
            if attempt < SMTP_SEND_MAX_ATTEMPTS and _retryable_smtp_failure(exc):
                time.sleep(1.8 * attempt)
                continue
            print(f"Email send failed: {exc}")
            _log_email_delivery(
                status="failed",
                subject=message.get("Subject", ""),
                recipient=message.get("To", ""),
                detail=str(exc),
            )
            return


def _log_email_delivery(status, subject, recipient, detail):
    log_dir = os.path.dirname(EMAIL_LOG_PATH)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat()
    line = f"{stamp}\t{status}\t{recipient}\t{subject}\t{detail}\n"
    with open(EMAIL_LOG_PATH, "a", encoding="utf-8") as log_file:
        log_file.write(line)


def _send_form_notification(form_key, title, fields, reply_to="", source_path=""):
    """Send a styled HTML email for form submissions."""
    html_body = render_template(
        "emails/form-notification.html",
        title=title,
        form_key=form_key,
        source_path=source_path,
        fields=fields,
    )
    text_lines = [f"{title} ({form_key})", f"Path: {source_path}", ""]
    text_lines.extend(
        [f"- {label}: {value if value else '(empty)'}" for label, value in fields]
    )

    message = EmailMessage()
    message["Subject"] = f"[AfriPixel] New {title}"
    message["From"] = MAIL_FROM
    message["To"] = MAIL_TO
    if MAIL_CC:
        message["Cc"] = MAIL_CC
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content("\n".join(text_lines))
    message.add_alternative(html_body, subtype="html")
    _send_email_message(message)


def _send_form_auto_reply(form_key, title, recipient, recipient_name):
    if not _looks_like_email(recipient):
        return

    next_step_map = {
        "contact": "Our team will review your message and get back to you within 24 hours.",
        "real-estate": "A real estate growth specialist will reach out to schedule your strategy call.",
        "virtual-tours": "Our virtual tours team will send a quote and timeline for your project.",
        "digital-marketing": "Our marketing team will review your details and share initial recommendations.",
        "content-creation": "A creative strategist will reach out with next steps tailored to your brief.",
    }
    subject_map = {
        "contact": "We've received your message",
        "real-estate": "Your real estate request is received",
        "virtual-tours": "Your virtual tours quote request is received",
        "digital-marketing": "Your marketing audit request is received",
        "content-creation": "Your content creation inquiry is received",
    }

    html_body = render_template(
        "emails/form-auto-reply.html",
        recipient_name=recipient_name or "there",
        title=title,
        next_step=next_step_map.get(form_key, "Our team will be in touch shortly."),
    )
    text_body = "\n".join(
        [
            f"Hi {recipient_name or 'there'},",
            "",
            f"Thank you for contacting AfriPixel about: {title}.",
            next_step_map.get(form_key, "Our team will be in touch shortly."),
            "",
            "AfriPixel Pinnacle Solutions",
            "support@afripixelsolutions.com",
            "+254 714 893 057",
        ]
    )

    message = EmailMessage()
    message["Subject"] = f"[AfriPixel] {subject_map.get(form_key, 'Thank you for contacting us')}"
    message["From"] = MAIL_FROM
    message["To"] = recipient
    message["Reply-To"] = MAIL_TO
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")
    _send_email_message(message)


SITE_BUSINESS_NAME = (os.getenv("SITE_BUSINESS_NAME") or "AfriPixel Pinnacle Solutions").strip()
SITE_PHONE = (os.getenv("SITE_PHONE") or "+254714893057").strip()
SITE_SCHEMA_DESCRIPTION = (
    os.getenv("SITE_SCHEMA_DESCRIPTION")
    or "Digital marketing, website development, virtual tours, and content creation in Kenya."
).strip()


def _schema_iso_datetime(value):
    if not value:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc).isoformat()
    return value.isoformat()


def _schema_logo_url():
    if DEFAULT_OG_IMAGE:
        return DEFAULT_OG_IMAGE
    try:
        return url_for("static", filename="img/afripixel-logo.png", _external=True)
    except RuntimeError:
        return _absolute_site_url("/assets/img/afripixel-logo.png")


def _schema_organization():
    org = {
        "@type": "Organization",
        "@id": _absolute_site_url("/#organization"),
        "name": SITE_BUSINESS_NAME,
        "alternateName": "AfriPixel",
        "url": _absolute_site_url("/"),
        "logo": {
            "@type": "ImageObject",
            "url": _schema_logo_url(),
        },
        "email": MAIL_TO,
        "description": SITE_SCHEMA_DESCRIPTION,
    }
    if SITE_PHONE:
        org["telephone"] = SITE_PHONE
    if GOOGLE_BUSINESS_REVIEWS_URL:
        org["sameAs"] = [GOOGLE_BUSINESS_REVIEWS_URL]
    return org


def _schema_professional_service():
    service = {
        "@type": "ProfessionalService",
        "@id": _absolute_site_url("/#business"),
        "name": SITE_BUSINESS_NAME,
        "url": _absolute_site_url("/"),
        "image": _schema_logo_url(),
        "description": SITE_SCHEMA_DESCRIPTION,
        "areaServed": {"@type": "Country", "name": "Kenya"},
        "address": {
            "@type": "PostalAddress",
            "addressCountry": "KE",
        },
    }
    if SITE_PHONE:
        service["telephone"] = SITE_PHONE
    if GOOGLE_BUSINESS_REVIEWS_URL:
        service["sameAs"] = [GOOGLE_BUSINESS_REVIEWS_URL]
    return service


def _schema_website():
    return {
        "@type": "WebSite",
        "@id": _absolute_site_url("/#website"),
        "url": _absolute_site_url("/"),
        "name": SITE_BUSINESS_NAME,
        "description": SITE_SCHEMA_DESCRIPTION,
        "publisher": {"@id": _absolute_site_url("/#organization")},
        "inLanguage": "en-KE",
    }


def _schema_webpage(path, name, description):
    path = _normalize_path(path)
    return {
        "@type": "WebPage",
        "@id": _absolute_site_url(f"{path}#webpage"),
        "url": _absolute_site_url(path),
        "name": (name or "").strip() or SITE_BUSINESS_NAME,
        "description": (description or "").strip() or SITE_SCHEMA_DESCRIPTION,
        "isPartOf": {"@id": _absolute_site_url("/#website")},
        "about": {"@id": _absolute_site_url("/#organization")},
        "inLanguage": "en-KE",
    }


def _schema_breadcrumb_list(items):
    elements = []
    for pos, (label, path) in enumerate(items, start=1):
        elements.append(
            {
                "@type": "ListItem",
                "position": pos,
                "name": label,
                "item": _absolute_site_url(path),
            }
        )
    return {
        "@type": "BreadcrumbList",
        "@id": _absolute_site_url(f"{items[-1][1] if items else '/'}#breadcrumb"),
        "itemListElement": elements,
    }


def _schema_blog_posting(post):
    path = f"/blog/{post.slug}"
    published = _schema_iso_datetime(post.published_at or post.created_at)
    modified = _schema_iso_datetime(post.updated_at or post.published_at or post.created_at)
    article = {
        "@type": "BlogPosting",
        "@id": _absolute_site_url(f"{path}#article"),
        "mainEntityOfPage": {"@id": _absolute_site_url(f"{path}#webpage")},
        "headline": post.title,
        "description": (post.seo_description or post.excerpt or "").strip(),
        "url": _absolute_site_url(path),
        "datePublished": published,
        "dateModified": modified,
        "author": {
            "@type": "Organization",
            "name": SITE_BUSINESS_NAME,
            "url": _absolute_site_url("/"),
        },
        "publisher": {
            "@type": "Organization",
            "name": SITE_BUSINESS_NAME,
            "logo": {
                "@type": "ImageObject",
                "url": _schema_logo_url(),
            },
        },
        "inLanguage": "en-KE",
        "isPartOf": {"@id": _absolute_site_url("/#website")},
    }
    if post.featured_image:
        img = resolve_media_url(post.featured_image)
        article["image"] = [img if img.startswith("http") else _absolute_site_url(img)]
    if post.category:
        article["articleSection"] = post.category.name
    return article


def _schema_case_study(study):
    path = f"/work/success-stories/{study['slug']}"
    return {
        "@type": "Article",
        "@id": _absolute_site_url(f"{path}#article"),
        "mainEntityOfPage": {"@id": _absolute_site_url(f"{path}#webpage")},
        "headline": study.get("title", ""),
        "description": (study.get("excerpt") or "").strip(),
        "url": _absolute_site_url(path),
        "author": {"@type": "Organization", "name": SITE_BUSINESS_NAME},
        "publisher": {
            "@type": "Organization",
            "name": SITE_BUSINESS_NAME,
            "logo": {"@type": "ImageObject", "url": _schema_logo_url()},
        },
        "image": study.get("hero_image_src") or study.get("card_image_src") or _schema_logo_url(),
        "inLanguage": "en-KE",
    }


def build_schema_ld_for_request():
    """JSON-LD @graph for the current public page (empty on admin routes)."""
    endpoint = request.endpoint or ""
    if endpoint.startswith("admin") or endpoint in {"favicon", "robots_txt", "sitemap_xml"}:
        return None
    if endpoint == "legacy_routes_listing":
        return None

    path = _current_request_path()
    seo = _seo_for_path(path)
    title = (seo.get("title") or "").strip()
    description = (seo.get("description") or "").strip()

    graph = [
        _schema_organization(),
        _schema_professional_service(),
        _schema_website(),
    ]

    if endpoint == "blog_post":
        slug = (request.view_args or {}).get("slug")
        post = BlogPost.query.filter_by(slug=slug, status="published").first() if slug else None
        if post:
            graph.append(_schema_webpage(path, post.title, description or post.excerpt))
            graph.append(_schema_blog_posting(post))
            graph.append(
                _schema_breadcrumb_list(
                    [
                        ("Home", "/"),
                        ("Blog", "/blog"),
                        (post.title, f"/blog/{post.slug}"),
                    ]
                )
            )
    elif endpoint == "case_study_detail":
        slug = (request.view_args or {}).get("slug")
        study = get_case_study_by_slug(slug) if slug else None
        if study:
            graph.append(_schema_webpage(path, study.get("title", ""), study.get("excerpt", "")))
            graph.append(_schema_case_study(study))
            graph.append(
                _schema_breadcrumb_list(
                    [
                        ("Home", "/"),
                        ("Success Stories", "/work/success-stories"),
                        (study.get("title", ""), f"/work/success-stories/{study['slug']}"),
                    ]
                )
            )
    elif endpoint == "blog_index":
        graph.append(_schema_webpage(path, title or "Blog", description))
        graph.append(_schema_breadcrumb_list([("Home", "/"), ("Blog", "/blog")]))
    else:
        graph.append(_schema_webpage(path, title, description))

    return {"@context": "https://schema.org", "@graph": graph}


CORE_ENDPOINTS = {
    "index",
    "services",
    "website_development",
    "our_works",
    "ecommerce_websites",
    "corporate_websites",
    "real_estate",
    "virtual_tours",
    "digital_marketing",
    "content_creation",
    "success_stories",
    "custom_systems",
    "about",
    "contact",
    "blog_index",
}


@app.context_processor
def inject_tracking_config():
    seo = _seo_for_path(_current_request_path())
    place_reviews, place_listing_uri = get_google_place_reviews_for_template()
    maps_link = place_listing_uri or GOOGLE_BUSINESS_REVIEWS_URL
    review_count = len(place_reviews) if place_reviews else 0
    return {
        "tracking": {
            "ga4_id": GA4_ID,
            "google_ads_id": GOOGLE_ADS_ID,
            "meta_pixel_id": META_PIXEL_ID,
            "search_console_verification": SEARCH_CONSOLE_VERIFICATION,
            "form_ads_labels": FORM_ADS_LABELS,
            "debug": TRACKING_DEBUG,
        },
        "seo_meta": seo,
        "admin_user": _current_admin(),
        "admin_role": _current_admin_role(),
        "admin_role_label": ADMIN_ROLE_LABELS.get(_current_admin_role(), ""),
        "tinymce_api_key": TINYMCE_API_KEY,
        "google_reviews_embed_src": GOOGLE_REVIEWS_EMBED_SRC,
        "google_business_reviews_url": GOOGLE_BUSINESS_REVIEWS_URL,
        "google_reviews_embed_height": GOOGLE_REVIEWS_EMBED_HEIGHT,
        "google_place_reviews": place_reviews,
        "google_maps_listing_uri": place_listing_uri,
        "google_reviews_maps_link": maps_link,
        "google_reviews_grid_columns": GOOGLE_REVIEWS_GRID_COLUMNS,
        "google_reviews_active_columns": _google_reviews_active_columns(review_count),
        "schema_ld": build_schema_ld_for_request(),
        "nav_custom_systems": get_nav_custom_systems(),
        **build_client_logo_entries(),
    }


with app.app_context():
    # Gunicorn multi-worker race: several processes may call create_all at once.
    try:
        db.create_all()
    except Exception as exc:
        message = str(exc).lower()
        if "already exists" not in message and "(1050" not in message:
            raise
    _blog_upload_dir()
    seed_admin_users_from_env()
    _refresh_legacy_redirect_map()
    if PageSeo.query.count() == 0:
        seed_page_seo_entries()


@app.before_request
def handle_legacy_redirects():
    if request.method not in ("GET", "HEAD"):
        return None
    path = _current_request_path()
    row = LegacyRedirect.query.filter_by(from_path=path, is_active=True).first()
    if row and row.to_path:
        return redirect(_normalize_path(row.to_path), code=301)
    target = _LEGACY_REDIRECT_MAP.get(path)
    if target:
        if isinstance(target, str) and target.startswith(("http://", "https://")):
            return redirect(target, code=301)
        if isinstance(target, str) and target.startswith("/"):
            return redirect(_normalize_path(target), code=301)
        return redirect(url_for(target), code=301)
    return None


@ext.register_generator
def sitemap_generator():
    for rule in app.url_map.iter_rules():
        if "GET" not in rule.methods or len(rule.arguments) != 0:
            continue
        if rule.endpoint not in CORE_ENDPOINTS:
            continue
        try:
            path = url_for(rule.endpoint)
        except RuntimeError:
            continue
        if _is_noindex_path(path):
            continue
        yield rule.endpoint, {}
    for study in get_case_studies():
        path = f"/work/success-stories/{study['slug']}"
        if not _is_noindex_path(path):
            yield "case_study_detail", {"slug": study["slug"]}
    for system in get_custom_systems():
        path = f"/custom-systems/{system['slug']}"
        if not _is_noindex_path(path):
            yield "custom_system_detail", {"slug": system["slug"]}
    posts = BlogPost.query.filter_by(status="published").all()
    for post in posts:
        path = f"/blog/{post.slug}"
        if not _is_noindex_path(path):
            yield "blog_post", {"slug": post.slug}


@app.route("/sitemap.xml", methods=["GET"])
def sitemap_xml():
    return ext.generate()


@app.route("/robots.txt")
def robots_txt():
    sitemap_url = _absolute_site_url("/sitemap.xml")
    body = "\n".join(
        [
            "User-agent: *",
            "Disallow: /admin/",
            "Allow: /",
            "",
            f"Sitemap: {sitemap_url}",
            "",
        ]
    )
    return Response(body, mimetype="text/plain")


@app.route("/favicon.ico")
def favicon():
    return send_from_directory(app.root_path, "afripixel.ico", mimetype="image/x-icon")


@app.route("/preview/afripixel-flow/", defaults={"subpath": ""}, endpoint="preview_afripixel_flow")
@app.route("/preview/afripixel-flow/<path:subpath>", endpoint="preview_afripixel_flow")
def preview_afripixel_flow(subpath):
    """
    Same-origin HTML preview for the homepage live browser.

    afripixelflow.co.ke sets X-Frame-Options: SAMEORIGIN, so it cannot be
    iframe-embedded directly. This route fetches the page and serves it from
    AfriPixel so Desktop/Tablet/Mobile preview works like the other projects.
    """
    upstream_host = "https://afripixelflow.co.ke"
    path = (subpath or "").lstrip("/")
    upstream = f"{upstream_host}/{path}" if path else f"{upstream_host}/"
    if request.query_string:
        upstream = f"{upstream}?{request.query_string.decode('utf-8', 'ignore')}"

    req = urllib.request.Request(
        upstream,
        headers={
            "User-Agent": request.headers.get(
                "User-Agent",
                "AfriPixelPreview/1.0 (+https://afripixel.co.ke)",
            ),
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=12) as upstream_resp:
            raw = upstream_resp.read()
            content_type = upstream_resp.headers.get("Content-Type", "text/html; charset=utf-8")
            charset = "utf-8"
            if "charset=" in content_type.lower():
                charset = content_type.split("charset=", 1)[-1].split(";", 1)[0].strip() or "utf-8"
            html = raw.decode(charset, errors="replace")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, socket.timeout):
        abort(502)

    # Keep CSS/JS/images loading from the real Flow origin.
    if re.search(r"<base\s", html, flags=re.I) is None:
        html = re.sub(
            r"(<head[^>]*>)",
            rf'\1<base href="{upstream_host}/">',
            html,
            count=1,
            flags=re.I,
        )

    # Rewrite only page links so in-preview clicks stay frameable.
    def _rewrite_flow_href(match):
        quote = match.group(1)
        url = match.group(2)
        parsed = urllib.parse.urlparse(url)
        if parsed.netloc and parsed.netloc.lower() not in {
            "afripixelflow.co.ke",
            "www.afripixelflow.co.ke",
        }:
            return match.group(0)
        path = parsed.path.lstrip("/")
        proxied = "/preview/afripixel-flow/" + path
        if parsed.query:
            proxied = f"{proxied}?{parsed.query}"
        if parsed.fragment:
            proxied = f"{proxied}#{parsed.fragment}"
        return f"href={quote}{proxied}{quote}"

    html = re.sub(
        r'href=(["\'])(https?://(?:www\.)?afripixelflow\.co\.ke[^"\']*)\1',
        _rewrite_flow_href,
        html,
        flags=re.I,
    )

    response = Response(html, status=200, content_type="text/html; charset=utf-8")
    response.headers["Cache-Control"] = "public, max-age=120"
    # Explicitly allow framing on this preview response.
    response.headers.pop("X-Frame-Options", None)
    return response


@app.route("/", endpoint="index")
def index():
    return render_template("index.html")


@app.route("/services", endpoint="services")
def services():
    return render_template("service.html")


@app.route("/work", endpoint="work")
def work():
    # Hub retired in favor of /custom-systems; keep our-work.html for reference.
    return redirect(url_for("custom_systems"), code=301)


@app.route("/work/website-development", endpoint="website_development")
def website_development():
    fp_cfg = load_featured_projects_config()
    fp_ctx = build_featured_projects_page_context(fp_cfg)
    return render_template(
        "website-development.html",
        portfolio_gifs=list_project_portfolio_files(WEBSITE_GIF_STATIC_DIR),
        portfolio_gif_static_rel=WEBSITE_GIF_STATIC_DIR,
        portfolio_section_title="Website previews",
        portfolio_section_intro=(
            "Our Previous Work."
        ),
        portfolio_gif_theme="light",
        portfolio_gif_layout="web-tiles",
        **fp_ctx,
    )


@app.route("/work/real-estate", methods=["GET", "POST"], endpoint="real_estate")
def real_estate():
    if request.method == "POST":
        _record_lead("real_estate", request.path, request.form)
        fields = _notification_fields_from_form(request.form)
        _send_form_notification(
            form_key="real-estate",
            title="Real Estate Strategy Call Request",
            fields=fields,
            reply_to=_clean(request.form.get("email")),
            source_path=request.path,
        )
        _send_form_auto_reply(
            form_key="real-estate",
            title="Real Estate Strategy Call Request",
            recipient=_clean(request.form.get("email")),
            recipient_name=_clean(request.form.get("name")),
        )
        return redirect(url_for("real_estate", sent=1), code=303)
    return render_template(
        "real-estate.html",
        featured_real_estate_videos=real_estate_featured_video_cards(
            load_real_estate_featured_videos_config()
        ),
    )


@app.route("/work/virtual-tours", methods=["GET", "POST"], endpoint="virtual_tours")
def virtual_tours():
    if request.method == "POST":
        _record_lead("virtual_tours", request.path, request.form)
        fields = _notification_fields_from_form(request.form)
        _send_form_notification(
            form_key="virtual-tours",
            title="Virtual Tours Quote Request",
            fields=fields,
            reply_to=_clean(request.form.get("email")),
            source_path=request.path,
        )
        _send_form_auto_reply(
            form_key="virtual-tours",
            title="Virtual Tours Quote Request",
            recipient=_clean(request.form.get("email")),
            recipient_name=_clean(request.form.get("fullName")),
        )
        return redirect(url_for("virtual_tours", sent=1), code=303)
    vt_cfg = load_virtual_tours_config()
    gif_files = list_project_portfolio_files(VIRTUALTOUR_GIF_STATIC_DIR)
    virtual_tour_cards = virtual_tour_cards_for_page(vt_cfg, gif_files, VIRTUALTOUR_GIF_STATIC_DIR)
    virtual_tour_grid_uses_gif = any(c.get("preview_is_gif") for c in virtual_tour_cards)
    return render_template(
        "virtual-tours.html",
        virtual_tour_cards=virtual_tour_cards,
        virtual_tour_grid_uses_gif=virtual_tour_grid_uses_gif,
        portfolio_gif_static_rel=VIRTUALTOUR_GIF_STATIC_DIR,
        portfolio_section_title="Explore Sample Virtual Tours",
        portfolio_section_intro=(
            'Click to view live Virtual Tours below'
        ),
    )


@app.route("/work/digital-marketing", methods=["GET", "POST"], endpoint="digital_marketing")
def digital_marketing():
    if request.method == "POST":
        _record_lead("digital_marketing", request.path, request.form)
        fields = _notification_fields_from_form(request.form)
        _send_form_notification(
            form_key="digital-marketing",
            title="Digital Marketing Audit Request",
            fields=fields,
            reply_to=_clean(request.form.get("email")),
            source_path=request.path,
        )
        _send_form_auto_reply(
            form_key="digital-marketing",
            title="Digital Marketing Audit Request",
            recipient=_clean(request.form.get("email")),
            recipient_name=_clean(request.form.get("name")),
        )
        return redirect(url_for("digital_marketing", sent=1), code=303)
    return render_template("digital-marketing.html")


@app.route("/work/content-creation", methods=["GET", "POST"], endpoint="content_creation")
def content_creation():
    if request.method == "POST":
        phone = _clean(request.form.get("phone"))
        if not phone:
            return render_template(
                "content-creation.html",
                **_content_creation_page_context(
                    form_error="Please enter your phone number.",
                ),
            ), 400
        _record_lead("content_creation", request.path, request.form)
        fields = _notification_fields_from_form(request.form)
        _send_form_notification(
            form_key="content-creation",
            title="Content Creation Inquiry",
            fields=fields,
            reply_to=_clean(request.form.get("email")),
            source_path=request.path,
        )
        _send_form_auto_reply(
            form_key="content-creation",
            title="Content Creation Inquiry",
            recipient=_clean(request.form.get("email")),
            recipient_name=_clean(request.form.get("name")),
        )
        return redirect(url_for("content_creation", sent=1), code=303)
    return render_template("content-creation.html", **_content_creation_page_context())


@app.route("/work/success-stories", endpoint="success_stories")
def success_stories():
    return render_template("success-stories.html", **build_success_stories_page_context())


@app.route("/work/success-stories/<slug>", endpoint="case_study_detail")
def case_study_detail(slug):
    study = get_case_study_by_slug(slug)
    if not study:
        abort(404)
    others = [s for s in get_case_studies() if s.get("slug") != study.get("slug")]
    return render_template(
        "case-studies/detail.html",
        study=study,
        related_case_studies=others[:3],
    )


@app.route("/our-works", endpoint="our_works")
def our_works():
    return render_template("our-works.html")


@app.route("/ecommerce-websites", endpoint="ecommerce_websites")
def ecommerce_websites():
    return render_template(
        "websites/ecommerce.html",
        **build_website_portfolio_context("ecommerce"),
    )


@app.route("/corporate-websites", endpoint="corporate_websites")
def corporate_websites():
    return render_template(
        "websites/corporate.html",
        **build_website_portfolio_context("corporate"),
    )


@app.route("/custom-systems", endpoint="custom_systems")
def custom_systems():
    return render_template("custom-systems/index.html", **build_custom_systems_page_context())


@app.route("/custom-systems/<slug>", endpoint="custom_system_detail")
def custom_system_detail(slug):
    system = get_custom_system_by_slug(slug)
    if not system:
        abort(404)
    systems = get_custom_systems()
    index = next((i for i, item in enumerate(systems) if item.get("slug") == system.get("slug")), 0)
    prev_system = systems[index - 1] if systems else None
    next_system = systems[(index + 1) % len(systems)] if systems else None
    if index == 0 and systems:
        prev_system = systems[-1]
    return render_template(
        "custom-systems/detail.html",
        system=system,
        custom_systems=systems,
        prev_system=prev_system,
        next_system=next_system,
    )


@app.route("/about", endpoint="about")
def about():
    return render_template("about.html")


@app.route("/contact", methods=["GET", "POST"], endpoint="contact")
def contact():
    if request.method == "POST":
        _record_lead("contact", request.path, request.form)
        fields = _notification_fields_from_form(request.form)
        _send_form_notification(
            form_key="contact",
            title="General Contact Inquiry",
            fields=fields,
            reply_to=_clean(request.form.get("email")),
            source_path=request.path,
        )
        _send_form_auto_reply(
            form_key="contact",
            title="General Contact Inquiry",
            recipient=_clean(request.form.get("email")),
            recipient_name=_clean(request.form.get("name")),
        )
        return redirect(url_for("contact", sent=1), code=303)
    return render_template("contact.html")


@app.route("/blog", endpoint="blog_index")
def blog_index():
    posts = _published_blog_posts_query().all()
    categories = BlogCategory.query.order_by(BlogCategory.name.asc()).all()
    return render_template("blog/index.html", posts=posts, categories=categories)


@app.route("/blog/<slug>", endpoint="blog_post")
def blog_post(slug):
    slug = _slugify(slug) or slug
    post = BlogPost.query.filter_by(slug=slug, status="published").first_or_404()
    return render_template(
        "blog/post.html",
        post=post,
        post_content_html=normalize_blog_html(post.content),
    )


@app.route("/admin/login", methods=["GET", "POST"], endpoint="admin_login")
def admin_login():
    if _is_admin_authenticated():
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        username = _clean(request.form.get("username"))
        password = request.form.get("password") or ""
        user = AdminUser.query.filter_by(username=username, is_active=True).first()
        if user and _verify_admin_password(user, password):
            session["admin_user_id"] = user.id
            session.pop("admin_user", None)
            flash("Welcome back.", "success")
            next_url = request.args.get("next") or url_for("admin_dashboard")
            return redirect(next_url)
        flash("Invalid credentials.", "error")
    return render_template("admin/login.html")


@app.route("/admin/logout", endpoint="admin_logout")
def admin_logout():
    session.pop("admin_user_id", None)
    session.pop("admin_user", None)
    return redirect(url_for("admin_login"))


@app.route("/admin/forgot-password", methods=["GET", "POST"], endpoint="admin_forgot_password")
def admin_forgot_password():
    if _is_admin_authenticated():
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        ident = _clean(request.form.get("identifier"))
        user = None
        if ident:
            if "@" in ident:
                user = AdminUser.query.filter_by(email=ident, is_active=True).first()
            else:
                user = AdminUser.query.filter_by(username=ident, is_active=True).first()
        if user and user.email:
            token = secrets.token_urlsafe(32)
            user.reset_token = token
            user.reset_token_expires = datetime.utcnow() + timedelta(hours=ADMIN_PASSWORD_RESET_HOURS)
            db.session.commit()
            reset_url = _absolute_site_url(f"/admin/reset-password/{token}")
            try:
                _send_password_reset_email(user, reset_url)
            except Exception:
                if TRACKING_DEBUG:
                    flash(f"Email failed. Reset link (dev): {reset_url}", "error")
                else:
                    flash("Could not send email. Contact your administrator.", "error")
                return render_template("admin/forgot_password.html")
            flash("If an account exists, a reset link was sent to the email on file.", "success")
            return redirect(url_for("admin_login"))
        flash("If an account exists, a reset link was sent to the email on file.", "success")
        return redirect(url_for("admin_login"))
    return render_template("admin/forgot_password.html")


@app.route("/admin/reset-password/<token>", methods=["GET", "POST"], endpoint="admin_reset_password")
def admin_reset_password(token):
    if _is_admin_authenticated():
        return redirect(url_for("admin_dashboard"))
    user = AdminUser.query.filter_by(reset_token=token, is_active=True).first()
    if not user or not user.reset_token_expires or user.reset_token_expires < datetime.utcnow():
        flash("This reset link is invalid or has expired.", "error")
        return redirect(url_for("admin_forgot_password"))
    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm = request.form.get("password_confirm") or ""
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("admin/reset_password.html", token=token)
        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("admin/reset_password.html", token=token)
        _set_admin_password(user, password)
        db.session.commit()
        flash("Password updated. You can sign in now.", "success")
        return redirect(url_for("admin_login"))
    return render_template("admin/reset_password.html", token=token)


@app.route("/admin/change-password", methods=["GET", "POST"], endpoint="admin_change_password")
@admin_required
def admin_change_password():
    user = _get_admin_user()
    if request.method == "POST":
        current = request.form.get("current_password") or ""
        password = request.form.get("password") or ""
        confirm = request.form.get("password_confirm") or ""
        if not _verify_admin_password(user, current):
            flash("Current password is incorrect.", "error")
            return render_template("admin/change_password.html")
        if len(password) < 8:
            flash("New password must be at least 8 characters.", "error")
            return render_template("admin/change_password.html")
        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("admin/change_password.html")
        _set_admin_password(user, password)
        db.session.commit()
        flash("Password changed successfully.", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin/change_password.html")


@app.route("/admin/users", endpoint="admin_users")
@superadmin_required
def admin_users():
    users = AdminUser.query.order_by(AdminUser.username.asc()).all()
    return render_template("admin/users_list.html", users=users, role_labels=ADMIN_ROLE_LABELS)


@app.route("/admin/users/new", methods=["GET", "POST"], endpoint="admin_user_new")
@superadmin_required
def admin_user_new():
    if request.method == "POST":
        username = _clean(request.form.get("username"))
        email = _clean(request.form.get("email"))
        role = _clean(request.form.get("role")) or ADMIN_ROLE_BLOG
        password = request.form.get("password") or ""
        if role not in ADMIN_ROLES:
            role = ADMIN_ROLE_BLOG
        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("admin/user_form.html", user=None, roles=ADMIN_ROLES, role_labels=ADMIN_ROLE_LABELS)
        if AdminUser.query.filter_by(username=username).first():
            flash("Username already exists.", "error")
            return render_template("admin/user_form.html", user=None, roles=ADMIN_ROLES, role_labels=ADMIN_ROLE_LABELS)
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("admin/user_form.html", user=None, roles=ADMIN_ROLES, role_labels=ADMIN_ROLE_LABELS)
        user = AdminUser(username=username, email=email, role=role, is_active=bool(request.form.get("is_active")))
        _set_admin_password(user, password)
        db.session.add(user)
        db.session.commit()
        flash("User created.", "success")
        return redirect(url_for("admin_users"))
    return render_template("admin/user_form.html", user=None, roles=ADMIN_ROLES, role_labels=ADMIN_ROLE_LABELS)


@app.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"], endpoint="admin_user_edit")
@superadmin_required
def admin_user_edit(user_id):
    user = AdminUser.query.get_or_404(user_id)
    if request.method == "POST":
        user.email = _clean(request.form.get("email"))
        role = _clean(request.form.get("role")) or user.role
        user.role = role if role in ADMIN_ROLES else user.role
        user.is_active = bool(request.form.get("is_active"))
        new_password = request.form.get("password") or ""
        if new_password:
            if len(new_password) < 8:
                flash("Password must be at least 8 characters.", "error")
                return render_template("admin/user_form.html", user=user, roles=ADMIN_ROLES, role_labels=ADMIN_ROLE_LABELS)
            _set_admin_password(user, new_password)
        db.session.commit()
        flash("User updated.", "success")
        return redirect(url_for("admin_users"))
    return render_template("admin/user_form.html", user=user, roles=ADMIN_ROLES, role_labels=ADMIN_ROLE_LABELS)


@app.route("/admin/users/<int:user_id>/reset-password", methods=["POST"], endpoint="admin_user_reset_password")
@superadmin_required
def admin_user_reset_password(user_id):
    user = AdminUser.query.get_or_404(user_id)
    token = secrets.token_urlsafe(32)
    user.reset_token = token
    user.reset_token_expires = datetime.utcnow() + timedelta(hours=ADMIN_PASSWORD_RESET_HOURS)
    db.session.commit()
    reset_url = _absolute_site_url(f"/admin/reset-password/{token}")
    if user.email:
        try:
            _send_password_reset_email(user, reset_url)
            flash(f"Password reset email sent to {user.email}.", "success")
        except Exception:
            flash(f"Email failed. Share this link: {reset_url}", "error")
    else:
        flash(f"No email on file. Share this link: {reset_url}", "error")
    return redirect(url_for("admin_user_edit", user_id=user.id))


@app.route("/admin", endpoint="admin_dashboard")
@admin_required
def admin_dashboard():
    total_leads = db.session.query(func.count(Lead.id)).scalar() or 0
    new_leads = db.session.query(func.count(Lead.id)).filter(Lead.status == "new").scalar() or 0
    published_posts = db.session.query(func.count(BlogPost.id)).filter(BlogPost.status == "published").scalar() or 0
    seo_entries = db.session.query(func.count(PageSeo.id)).scalar() or 0
    recent_leads = Lead.query.order_by(Lead.created_at.desc()).limit(8).all()
    return render_template(
        "admin/dashboard.html",
        total_leads=total_leads,
        new_leads=new_leads,
        published_posts=published_posts,
        seo_entries=seo_entries,
        recent_leads=recent_leads,
    )


@app.route("/admin/google-reviews", endpoint="admin_google_reviews")
@superadmin_required
def admin_google_reviews():
    refresh = request.args.get("refresh") == "1"
    if refresh:
        flash("Google reviews cache cleared and data refreshed.", "success")
    status = get_google_reviews_debug_status(refresh=refresh)
    public_test_url = url_for("digital_marketing") + "#google-reviews"
    return render_template(
        "admin/google_reviews.html",
        status=status,
        public_test_url=public_test_url,
    )


@app.route("/admin/leads", endpoint="admin_leads")
@admin_required
def admin_leads():
    status = _clean(request.args.get("status"))
    q = _clean(request.args.get("q")).lower()
    form_type = _clean(request.args.get("form_type"))
    export = _clean(request.args.get("export"))
    page = max(int(_clean(request.args.get("page")) or "1"), 1)
    per_page = 25
    query = Lead.query
    if status:
        query = query.filter(Lead.status == status)
    if form_type:
        query = query.filter(Lead.form_type == form_type)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Lead.name.ilike(like))
            | (Lead.email.ilike(like))
            | (Lead.phone.ilike(like))
            | (Lead.company.ilike(like))
        )
    ordered_query = query.order_by(Lead.created_at.desc())
    if export == "csv":
        rows = ordered_query.all()
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(
            [
                "id",
                "created_at",
                "form_type",
                "status",
                "name",
                "email",
                "phone",
                "company",
                "service",
                "message",
                "source_path",
            ]
        )
        for row in rows:
            writer.writerow(
                [
                    row.id,
                    row.created_at.isoformat() if row.created_at else "",
                    row.form_type,
                    row.status,
                    row.name,
                    row.email,
                    row.phone,
                    row.company,
                    row.service,
                    row.message,
                    row.source_path,
                ]
            )
        filename = f"afripixel-leads-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}.csv"
        return Response(
            stream.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    pagination = ordered_query.paginate(page=page, per_page=per_page, error_out=False)
    leads = pagination.items
    form_types = [row[0] for row in db.session.query(Lead.form_type).distinct().all()]
    return render_template(
        "admin/leads.html",
        leads=leads,
        form_types=form_types,
        pagination=pagination,
    )


@app.route("/admin/leads/<int:lead_id>", methods=["GET", "POST"], endpoint="admin_lead_detail")
@admin_required
def admin_lead_detail(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    if request.method == "POST":
        lead.status = _clean(request.form.get("status")) or lead.status
        lead.notes = _clean(request.form.get("notes"))
        db.session.commit()
        flash("Lead updated.", "success")
        return redirect(url_for("admin_lead_detail", lead_id=lead.id))
    lead_payload = {}
    try:
        raw = json.loads(lead.payload_json or "{}")
        if isinstance(raw, dict):
            lead_payload = raw
    except (TypeError, ValueError):
        lead_payload = {}
    return render_template("admin/lead_detail.html", lead=lead, lead_payload=lead_payload)


@app.route("/admin/blog", endpoint="admin_blog")
@admin_required
def admin_blog():
    posts = BlogPost.query.order_by(BlogPost.created_at.desc()).all()
    return render_template("admin/blog_list.html", posts=posts)


def _blog_featured_image_from_request(existing=""):
    """Featured image: file upload only (no URL field)."""
    if request.form.get("featured_remove") == "1":
        return ""
    uploaded = _save_blog_image(request.files.get("featured_file"))
    if uploaded:
        return uploaded
    return (existing or "").strip()


@app.route("/admin/blog/upload-image", methods=["POST"], endpoint="admin_blog_upload_image")
@admin_required
def admin_blog_upload_image():
    rel = _save_blog_image(request.files.get("file"))
    if not rel:
        return jsonify({"error": "Invalid image file."}), 400
    return jsonify({"location": resolve_media_url(rel)})


@app.route("/admin/blog/new", methods=["GET", "POST"], endpoint="admin_blog_new")
@admin_required
def admin_blog_new():
    categories = BlogCategory.query.order_by(BlogCategory.name.asc()).all()
    if request.method == "POST":
        title = _clean(request.form.get("title"))
        if not title:
            flash("Title is required.", "error")
            return render_template("admin/blog_form.html", post=None, categories=categories)
        post = BlogPost(
            title=title,
            slug=_build_post_slug(title),
            excerpt=_clean(request.form.get("excerpt")),
            content=request.form.get("content") or "",
            featured_image=_blog_featured_image_from_request(),
            status=_clean(request.form.get("status")) or "draft",
            seo_title=_clean(request.form.get("seo_title")),
            seo_description=_clean(request.form.get("seo_description")),
            seo_keywords=_clean(request.form.get("seo_keywords")),
            canonical_url=_clean(request.form.get("canonical_url")),
        )
        category_id = _clean(request.form.get("category_id"))
        if category_id.isdigit():
            post.category_id = int(category_id)
        if post.status == "published":
            post.published_at = datetime.utcnow()
        db.session.add(post)
        db.session.commit()
        flash("Post created.", "success")
        return redirect(url_for("admin_blog"))
    return render_template("admin/blog_form.html", post=None, categories=categories)


@app.route("/admin/blog/<int:post_id>/edit", methods=["GET", "POST"], endpoint="admin_blog_edit")
@admin_required
def admin_blog_edit(post_id):
    post = BlogPost.query.get_or_404(post_id)
    categories = BlogCategory.query.order_by(BlogCategory.name.asc()).all()
    if request.method == "POST":
        title = _clean(request.form.get("title"))
        if not title:
            flash("Title is required.", "error")
            return render_template("admin/blog_form.html", post=post, categories=categories)
        post.title = title
        post.slug = _build_post_slug(title, post.id)
        post.excerpt = _clean(request.form.get("excerpt"))
        post.content = request.form.get("content") or ""
        post.featured_image = _blog_featured_image_from_request(existing=post.featured_image)
        post.status = _clean(request.form.get("status")) or post.status
        post.seo_title = _clean(request.form.get("seo_title"))
        post.seo_description = _clean(request.form.get("seo_description"))
        post.seo_keywords = _clean(request.form.get("seo_keywords"))
        post.canonical_url = _clean(request.form.get("canonical_url"))
        category_id = _clean(request.form.get("category_id"))
        post.category_id = int(category_id) if category_id.isdigit() else None
        if post.status == "published" and not post.published_at:
            post.published_at = datetime.utcnow()
        db.session.commit()
        flash("Post updated.", "success")
        return redirect(url_for("admin_blog"))
    return render_template("admin/blog_form.html", post=post, categories=categories)


@app.route("/admin/blog/<int:post_id>/delete", methods=["POST"], endpoint="admin_blog_delete")
@admin_required
def admin_blog_delete(post_id):
    post = BlogPost.query.get_or_404(post_id)
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "success")
    return redirect(url_for("admin_blog"))


@app.route("/admin/blog/categories", methods=["GET", "POST"], endpoint="admin_blog_categories")
@admin_required
def admin_blog_categories():
    if request.method == "POST":
        name = _clean(request.form.get("name"))
        if name:
            category = BlogCategory(name=name, slug=_slugify(name))
            if not BlogCategory.query.filter_by(slug=category.slug).first():
                db.session.add(category)
                db.session.commit()
                flash("Category added.", "success")
            else:
                flash("Category already exists.", "error")
    categories = BlogCategory.query.order_by(BlogCategory.name.asc()).all()
    return render_template("admin/blog_categories.html", categories=categories)


@app.route("/admin/seo", endpoint="admin_seo")
@superadmin_required
def admin_seo():
    entries = PageSeo.query.order_by(PageSeo.path.asc()).all()
    known_paths = get_public_seo_paths()
    missing_paths = [p for p in known_paths if not PageSeo.query.filter_by(path=p).first()]
    return render_template(
        "admin/seo_list.html",
        entries=entries,
        missing_paths=missing_paths,
        site_url=app.config.get("SITE_URL") or "",
    )


@app.route("/admin/seo/seed", methods=["POST"], endpoint="admin_seo_seed")
@superadmin_required
def admin_seo_seed():
    overwrite = bool(request.form.get("overwrite"))
    created, updated = seed_page_seo_entries(overwrite=overwrite)
    flash(f"SEO seed complete: {created} created, {updated} updated.", "success")
    return redirect(url_for("admin_seo"))


@app.route("/admin/seo/new", methods=["GET", "POST"], endpoint="admin_seo_new")
@superadmin_required
def admin_seo_new():
    if request.method == "POST":
        path = _normalize_path(_clean(request.form.get("path")))
        if not path or PageSeo.query.filter_by(path=path).first():
            flash("Provide a unique path.", "error")
            return render_template("admin/seo_form.html", item=None, known_paths=get_public_seo_paths())
        canonical = _clean(request.form.get("canonical_url")) or _absolute_site_url(path)
        item = PageSeo(
            path=path,
            title=_clean(request.form.get("title")),
            description=_clean(request.form.get("description")),
            canonical_url=canonical,
            og_title=_clean(request.form.get("og_title")),
            og_description=_clean(request.form.get("og_description")),
            og_image=_clean(request.form.get("og_image")),
            noindex=bool(request.form.get("noindex")),
        )
        db.session.add(item)
        db.session.commit()
        flash("SEO entry created.", "success")
        return redirect(url_for("admin_seo"))
    return render_template("admin/seo_form.html", item=None, known_paths=get_public_seo_paths())


@app.route("/admin/seo/<int:item_id>/edit", methods=["GET", "POST"], endpoint="admin_seo_edit")
@superadmin_required
def admin_seo_edit(item_id):
    item = PageSeo.query.get_or_404(item_id)
    if request.method == "POST":
        path = _normalize_path(_clean(request.form.get("path")))
        item.path = path
        item.title = _clean(request.form.get("title"))
        item.description = _clean(request.form.get("description"))
        item.canonical_url = _clean(request.form.get("canonical_url")) or _absolute_site_url(path)
        item.og_title = _clean(request.form.get("og_title"))
        item.og_description = _clean(request.form.get("og_description"))
        item.og_image = _clean(request.form.get("og_image"))
        item.noindex = bool(request.form.get("noindex"))
        db.session.commit()
        flash("SEO entry updated.", "success")
        return redirect(url_for("admin_seo"))
    return render_template("admin/seo_form.html", item=item, known_paths=get_public_seo_paths())


@app.route("/admin/redirects", endpoint="admin_redirects")
@superadmin_required
def admin_redirects():
    entries = LegacyRedirect.query.order_by(LegacyRedirect.from_path.asc()).all()
    json_count = len(_LEGACY_REDIRECT_MAP)
    return render_template("admin/redirects_list.html", entries=entries, json_count=json_count)


@app.route("/admin/redirects/new", methods=["GET", "POST"], endpoint="admin_redirect_new")
@superadmin_required
def admin_redirect_new():
    if request.method == "POST":
        from_path = _normalize_path(_clean(request.form.get("from_path")))
        to_path = _normalize_path(_clean(request.form.get("to_path")))
        if not from_path or not to_path:
            flash("Both old and new paths are required.", "error")
            return render_template("admin/redirect_form.html", item=None)
        if LegacyRedirect.query.filter_by(from_path=from_path).first():
            flash("That old URL already has a redirect.", "error")
            return render_template("admin/redirect_form.html", item=None)
        item = LegacyRedirect(
            from_path=from_path,
            to_path=to_path,
            note=_clean(request.form.get("note")),
            is_active=bool(request.form.get("is_active")),
        )
        db.session.add(item)
        db.session.commit()
        flash("Redirect created.", "success")
        return redirect(url_for("admin_redirects"))
    return render_template("admin/redirect_form.html", item=None)


@app.route("/admin/redirects/<int:item_id>/edit", methods=["GET", "POST"], endpoint="admin_redirect_edit")
@superadmin_required
def admin_redirect_edit(item_id):
    item = LegacyRedirect.query.get_or_404(item_id)
    if request.method == "POST":
        item.from_path = _normalize_path(_clean(request.form.get("from_path")))
        item.to_path = _normalize_path(_clean(request.form.get("to_path")))
        item.note = _clean(request.form.get("note"))
        item.is_active = bool(request.form.get("is_active"))
        db.session.commit()
        flash("Redirect updated.", "success")
        return redirect(url_for("admin_redirects"))
    return render_template("admin/redirect_form.html", item=item)


@app.route("/admin/redirects/import-json", methods=["POST"], endpoint="admin_redirects_import_json")
@superadmin_required
def admin_redirects_import_json():
    _refresh_legacy_redirect_map()
    created = seed_legacy_redirects_from_json()
    flash(f"Imported {created} redirect(s) from legacy_redirects.json into the database.", "success")
    return redirect(url_for("admin_redirects"))


@app.route("/legacy-routes")
def legacy_routes_listing():
    return redirect(url_for("index"), code=301)


def _apply_site_base_middleware():
    """Passenger/cPanel subfolder installs: SCRIPT_NAME + stripped PATH_INFO."""
    base = (app.config.get("SITE_BASE_PATH") or "").strip().rstrip("/")
    if not base:
        return

    class _ScriptNameMiddleware:
        def __init__(self, inner, script_root):
            self.inner = inner
            self.script_root = script_root

        def __call__(self, environ, start_response):
            environ["SCRIPT_NAME"] = self.script_root
            path = environ.get("PATH_INFO") or "/"
            if path.startswith(self.script_root):
                environ["PATH_INFO"] = path[len(self.script_root) :] or "/"
            return self.inner(environ, start_response)

    app.wsgi_app = _ScriptNameMiddleware(app.wsgi_app, base)


_apply_site_base_middleware()


if __name__ == "__main__":
    app.run(host="0.0.0.0")