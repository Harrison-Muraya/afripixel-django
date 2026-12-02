"""JSON-backed portfolio and media context builders for public pages."""
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from django.conf import settings
from django.templatetags.static import static

STATIC_DIR = settings.BASE_DIR / "static"


def static_file(relative):
    relative = str(relative or "").replace("\\", "/").lstrip("/")
    return static(relative) if (STATIC_DIR / Path(relative)).is_file() else ""


def safe_http_url(value):
    value = str(value or "").strip()
    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"} and parsed.netloc and not parsed.username and not parsed.password:
        return value
    return ""


def _youtube_id(value):
    parsed = urlparse(value)
    host, path = (parsed.netloc or "").lower(), (parsed.path or "").strip("/")
    parts = path.split("/") if path else []
    if host.endswith("youtu.be"):
        return parts[0][:64] if parts else ""
    if host.endswith(("youtube.com", "youtube-nocookie.com")):
        if len(parts) > 1 and parts[0] in {"embed", "shorts", "live"}:
            return parts[1][:64]
        return (parse_qs(parsed.query).get("v") or [""])[0][:64]
    return ""


def _field(row, defaults, aliases, fallback=""):
    value = next((row[key] for key in aliases if key in row), None)
    if value is None:
        value = next((defaults[key] for key in aliases if key in defaults and defaults[key] is not None), fallback)
    return str(value or "").strip()


def _video_card(raw, defaults, category="", index=1, fallback_badge="", fallback_meta=""):
    row = {"url": raw} if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
    url = safe_http_url(row.get("url") or row.get("link") or row.get("youtube") or row.get("href"))
    video_id = _youtube_id(url)
    if not video_id:
        return None
    title = _field(row, defaults, ("title", "name", "heading"), f"Featured walkthrough {index}")
    meta = _field(row, defaults, ("meta", "subtitle", "location", "description"), fallback_meta)
    badge = _field(row, defaults, ("badge", "label", "tag"), category or fallback_badge)
    return {"embed_src": f"https://www.youtube-nocookie.com/embed/{video_id}?rel=0&modestbranding=1", "title": title, "meta": meta, "badge": badge, "iframe_title": title or "Video showcase", "tag": category}


def real_estate_video_cards(cfg):
    defaults = cfg.get("defaults", {}) if isinstance(cfg, dict) else {}
    defaults = defaults if isinstance(defaults, dict) else {}
    rows = cfg.get("videos", []) if isinstance(cfg, dict) else []
    cards = []
    for row in rows if isinstance(rows, list) else []:
        card = _video_card(row, defaults, index=len(cards) + 1, fallback_badge="Reference walkthrough", fallback_meta="Reference walkthrough · Nairobi & regional campaigns")
        if card:
            cards.append(card)
    return cards


def content_creation_context(cfg):
    defaults = cfg.get("defaults", {}) if isinstance(cfg, dict) else {}
    defaults = defaults if isinstance(defaults, dict) else {}
    cards, labels = [], []
    categories = cfg.get("categories", []) if isinstance(cfg, dict) else []
    if isinstance(categories, list) and categories:
        for category in categories:
            if not isinstance(category, dict):
                continue
            label = str(category.get("label") or category.get("name") or category.get("tag") or "").strip()
            if not label:
                continue
            if label not in labels:
                labels.append(label)
            for raw in category.get("items", category.get("videos", [])) or []:
                card = _video_card(raw, defaults, category=label, index=len(cards) + 1, fallback_badge="Videography")
                if card:
                    cards.append(card)
    else:
        groups = {}
        for raw in cfg.get("videos", []) if isinstance(cfg, dict) else []:
            row = {"url": raw} if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
            group = str(row.get("badge") or row.get("label") or row.get("tag") or "Uncategorized").strip()
            groups.setdefault(group, []).append(raw)
        for label, items in groups.items():
            labels.append(label)
            for raw in items:
                card = _video_card(raw, defaults, category=label, index=len(cards) + 1, fallback_badge="Videography")
                if card:
                    cards.append(card)
    return {"cc_portfolio_intro_title": cfg.get("section_title", "Our Portfolio") if isinstance(cfg, dict) else "Our Portfolio",
            "cc_portfolio_intro_subtitle": cfg.get("section_subtitle", "Explore content built across industries, crafted to engage and convert.") if isinstance(cfg, dict) else "Explore content built across industries, crafted to engage and convert.",
            "cc_portfolio_filters": ["All"] + labels, "cc_portfolio_cards": cards}


def featured_projects_context(cfg):
    root = str(cfg.get("base_dir") or "img/project/featured").strip("/") if isinstance(cfg, dict) else "img/project/featured"
    categories = cfg.get("categories", []) if isinstance(cfg, dict) else []
    cards, labels = [], []
    for category in categories if isinstance(categories, list) else []:
        if not isinstance(category, dict):
            continue
        label = str(category.get("label") or category.get("name") or category.get("tag") or "").strip()
        if not label:
            continue
        folder = str(category.get("folder") or re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")).strip("/")
        if label not in labels:
            labels.append(label)
        folder_rel = f"{root}/{folder}"
        available = {p.name.lower(): p.name for p in (STATIC_DIR / Path(folder_rel)).glob("*") if p.is_file() and p.suffix.lower() == ".gif"} if (STATIC_DIR / Path(folder_rel)).is_dir() else {}
        for raw in category.get("items", category.get("projects", [])) or []:
            item = {"gif": raw} if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
            name = Path(str(item.get("gif") or item.get("file") or "")).name
            actual = available.get(name.lower())
            if not actual:
                continue
            title = str(item.get("title") or item.get("name") or Path(actual).stem.replace("-", " ").title()).strip()
            href = safe_http_url(item.get("href") or item.get("link") or item.get("url")) or "#"
            cards.append({"tag": label, "title": title, "description": item.get("description") or item.get("subtitle") or "", "href": href, "preview_static": f"{folder_rel}/{actual}"})
    return {"featured_projects_intro_title": (cfg.get("section_title") or "Featured Projects") if isinstance(cfg, dict) else "Featured Projects",
            "featured_projects_intro_subtitle": (cfg.get("section_subtitle") or "Browse our portfolio of successful website projects") if isinstance(cfg, dict) else "Browse our portfolio of successful website projects",
            "featured_projects_filters": ["All"] + labels, "featured_projects_cards": cards}


def virtual_tour_cards(cfg, gif_files, static_rel):
    gif_files = sorted(gif_files or [])
    gif_by_lower = {name.lower(): name for name in gif_files}
    rows = cfg.get("tours", []) if isinstance(cfg, dict) else []
    cards = []
    for index, row in enumerate(rows if isinstance(rows, list) else []):
        if not isinstance(row, dict) or not str(row.get("title") or "").strip():
            continue
        gif = row.get("gif_file") or row.get("gif") or row.get("file") or row.get("filename") or ""
        preview = row.get("preview") or row.get("image") or ""
        if not gif and not preview and gif_files:
            gif = gif_files[index % len(gif_files)]
        actual = gif_by_lower.get(Path(str(gif)).name.lower(), "")
        is_gif = bool(actual)
        image_url = safe_http_url(preview) if not is_gif else ""
        cards.append({"title": str(row.get("title")).strip(), "tour_url": safe_http_url(row.get("url") or row.get("tour_url") or row.get("link")),
                      "category": str(row.get("category") or row.get("type") or "").strip(), "rooms": str(row.get("rooms") or "").strip(),
                      "preview_is_gif": is_gif, "preview_static": f"{static_rel}/{actual}" if actual else "", "preview_image_url": image_url})
    if not cards and gif_files:
        cards = [{"title": Path(name).stem.replace("-", " ").title(), "tour_url": "", "category": "", "rooms": "", "preview_is_gif": True, "preview_static": f"{static_rel}/{name}", "preview_image_url": ""} for name in gif_files]
    return cards


def enrich_custom_systems(rows):
    systems = [dict(row) for row in rows if isinstance(row, dict) and row.get("slug")]
    for index, item in enumerate(systems):
        slug = item["slug"].strip()
        base = f"img/custom-systems/{slug}"
        def choose(preferred, fallback):
            for name in [preferred] + fallback:
                src = static_file(f"{base}/{name}") if name else ""
                if src:
                    return src
            return ""
        item["card_image_src"] = choose(item.get("card_image"), ["card.webp", "card.png", "card.jpg", "hero.webp", "hero.png", "hero.jpg"])
        item["hero_image_src"] = choose(item.get("hero_image"), ["hero.webp", "hero.png", "hero.jpg", "desktop-1.webp", "desktop-1.png", "desktop-1.jpg"])
        for key in ("screenshots_main", "screenshots_additional"):
            shots = []
            for original in item.get(key, []) if isinstance(item.get(key), list) else []:
                if not isinstance(original, dict):
                    continue
                shot = dict(original)
                slot = str(shot.get("slot") or "").strip()
                shot["src"] = choose("", [f"{slot}.{ext}" for ext in ("webp", "png", "jpg", "jpeg")]) if slot else ""
                shot["placeholder"] = not bool(shot["src"])
                shots.append(shot)
            item[key] = shots
        video = item.get("video") if isinstance(item.get("video"), dict) else {}
        video = dict(video)
        video_dir = STATIC_DIR / "videos" / "custom-systems" / slug
        filename = video.get("filename") or ""
        video_candidates = ([filename] if filename else []) + [
            f"{slug}.mp4", f"{slug}.webm", "walkthrough.mp4", "walkthrough.webm"
        ]
        video["src"] = ""
        for candidate in dict.fromkeys(name for name in video_candidates if name):
            if (video_dir / candidate).is_file():
                video["src"] = static_file(f"videos/custom-systems/{slug}/{candidate}")
                video["filename"] = candidate
                break
        poster_candidates = [video.get("poster") or "", "video-poster.jpg", "video-poster.webp",
                             "video-poster.png", "hero.png", "hero.jpg", "desktop-1.png"]
        video["poster_src"] = ""
        for candidate in dict.fromkeys(name for name in poster_candidates if name):
            image_source = choose(candidate, [])
            if image_source:
                video["poster_src"] = image_source
                break
        item["video"] = video
        item["index"], item["total"] = index, len(systems)
    return systems
