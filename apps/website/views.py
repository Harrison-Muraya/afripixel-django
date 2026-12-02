"""Public website views migrated from the Flask application."""
import json
from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.db.utils import DatabaseError
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.utils import timezone
from django.utils.text import slugify
from apps.blog.models import BlogCategory, BlogPost
from apps.blog.sanitizer import sanitize_blog_html
from apps.core.db import legacy_database_exists
from apps.leads.models import Lead
from apps.notifications.email import send_lead_notifications
from apps.website.content import enrich_custom_systems, safe_http_url, static_file

DATA_DIR = settings.BASE_DIR / "data"
STATIC_DIR = settings.BASE_DIR / "static"


def load_json(name, default=None):
    try:
        value = json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
        return value if isinstance(value, (dict, list)) else (default if default is not None else {})
    except (OSError, ValueError, TypeError):
        return default if default is not None else {}


def static_if_exists(relative_path):
    relative_path = str(relative_path or "").replace("\\", "/").lstrip("/")
    return static(relative_path) if (STATIC_DIR / Path(relative_path)).is_file() else ""


def get_case_studies():
    data = load_json("case_studies.json", {})
    rows = data.get("studies", []) if isinstance(data, dict) else []
    output = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not row.get("slug"):
            continue
        item = dict(row)
        for kind in ("card", "hero"):
            explicit = safe_http_url(item.get(f"{kind}_image_url"))
            filename = item.get(f"{kind}_image") or ""
            item[f"{kind}_image_src"] = explicit or static_file(f"img/case-studies/{item['slug']}/{filename}")
        output.append(item)
    return output


def get_custom_systems():
    data = load_json("custom_systems.json", {})
    rows = data.get("systems", []) if isinstance(data, dict) else []
    return enrich_custom_systems(rows if isinstance(rows, list) else [])


def get_portfolio(kind):
    data = load_json("website_portfolios.json", {})
    page = data.get(kind) if isinstance(data, dict) else None
    if not isinstance(page, dict):
        raise Http404
    page = dict(page)
    page_slug = page.get("slug") or kind
    projects = page.get("projects") if isinstance(page.get("projects"), list) else []
    page["projects"] = projects
    items = projects + ([page["spotlight"]] if isinstance(page.get("spotlight"), dict) else [])
    for project in items:
        project["previews"] = {}
        preview_dir = project.get("preview_dir") or project.get("slug") or ""
        for device in ("desktop", "tablet", "mobile"):
            for ext in ("jpg", "png", "webp"):
                src = static_file(f"img/work-pages/{page_slug}/{preview_dir}/{device}.{ext}")
                if src:
                    project["previews"][device] = src
                    break
        project["has_previews"] = bool(project["previews"])
    return page


def _files_in_static_dir(relative, suffix=None):
    folder = STATIC_DIR / Path(relative)
    if not folder.is_dir():
        return []
    return sorted(file.name for file in folder.iterdir() if file.is_file() and (suffix is None or file.suffix.lower() == suffix))


def lead_from_request(request, form_type):
    fields = {key: "\n".join(request.POST.getlist(key)).strip() for key in request.POST.keys()}
    payload = {}
    for key in request.POST.keys():
        values = [value.strip() for value in request.POST.getlist(key)]
        payload[key] = values[0] if len(values) == 1 else values
    email = fields.get("email", "")
    name = fields.get("name") or fields.get("fullName") or ""
    phone = fields.get("phone") or fields.get("telephone") or ""
    now = timezone.now()
    Lead.objects.create(
        form_type=form_type, name=name[:180], email=email[:220], phone=phone[:60],
        company=fields.get("company", "")[:180],
        service=(fields.get("service") or fields.get("propertyType") or fields.get("business") or "")[:180],
        message=fields.get("message") or fields.get("channels") or fields.get("location") or "",
        source_path=request.path, status="new", notes="",
        payload_json=json.dumps(payload, ensure_ascii=False), created_at=now, updated_at=now,
    )
    send_lead_notifications(form_type, request.path, request.POST)


def _submit_lead(request, template, form_type, **context):
    if request.method == "POST":
        if form_type == "content_creation" and not (request.POST.get("phone") or "").strip():
            return render(request, template, {**context, "form_error": "Please enter your phone number."}, status=400)
        try:
            lead_from_request(request, form_type)
        except DatabaseError:
            messages.error(request, "We could not submit your request right now. Please try again or contact us by phone.")
            return render(request, template, context, status=503)
        messages.success(request, "Thank you. Your request has been received.")
        response = HttpResponseRedirect(request.path + "?sent=1")
        response.status_code = 303
        return response
    return render(request, template, context)


def index(request):
    return render(request, "index.html")


def services(request):
    return render(request, "service.html")


def work(request):
    return redirect("custom_systems", permanent=True)


def our_works(request):
    return render(request, "our-works.html")


def ecommerce_websites(request):
    return render(request, "websites/ecommerce.html", {"portfolio": get_portfolio("ecommerce"), "portfolio_kind": "ecommerce"})


def corporate_websites(request):
    return render(request, "websites/corporate.html", {"portfolio": get_portfolio("corporate"), "portfolio_kind": "corporate"})


def custom_systems(request):
    cfg = load_json("custom_systems.json", {})
    page = cfg.get("page", {}) if isinstance(cfg, dict) else {}
    systems = get_custom_systems()
    hero = static_if_exists(f"img/custom-systems/landing/{page.get('hero_image', 'hero.jpg')}")
    return render(request, "custom-systems/index.html", {"cs_page": page, "custom_systems": systems,
        "cs_hero_title": page.get("headline", "Custom Systems"), "cs_hero_supporting": page.get("supporting_copy", ""),
        "cs_hero_image_src": hero, "cs_hero_image_alt": page.get("hero_image_alt", "AfriPixel Custom Systems")})


def custom_system_detail(request, slug):
    systems = get_custom_systems()
    index = next((i for i, item in enumerate(systems) if item.get("slug") == slug), None)
    if index is None:
        raise Http404
    return render(request, "custom-systems/detail.html", {"system": systems[index], "custom_systems": systems,
        "prev_system": systems[index - 1], "next_system": systems[(index + 1) % len(systems)]})


def about(request):
    return render(request, "about.html")


def contact(request):
    return _submit_lead(request, "contact.html", "contact")


def blog_index(request):
    if not legacy_database_exists():
        return render(request, "blog/index.html", {"posts": [], "categories": []})
    try:
        posts = BlogPost.objects.filter(status="published").select_related("category").order_by("-published_at", "-created_at")
        categories = BlogCategory.objects.all()
        return render(request, "blog/index.html", {"posts": posts, "categories": categories})
    except DatabaseError:
        return render(request, "blog/index.html", {"posts": [], "categories": []})


def blog_post(request, slug):
    slug = slugify(slug) or slug
    if not legacy_database_exists():
        raise Http404
    try:
        post = BlogPost.objects.get(slug=slug, status="published")
    except (BlogPost.DoesNotExist, DatabaseError):
        raise Http404
    return render(request, "blog/post.html", {"post": post, "post_content_html": sanitize_blog_html(post.content or "")})


