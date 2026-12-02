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
from apps.website.content import content_creation_context, enrich_custom_systems, featured_projects_context, real_estate_video_cards, safe_http_url, static_file, virtual_tour_cards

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


def website_development(request):
    base = "img/project/website"
    cfg = load_json("featured_projects.json", {})
    context = {"portfolio_gifs": _files_in_static_dir(base, ".gif"), "portfolio_gif_static_rel": base,
        "portfolio_section_title": "Website previews", "portfolio_section_intro": "Our Previous Work.",
        "portfolio_section_kicker": "", "portfolio_gif_theme": "light", "portfolio_gif_layout": "web-tiles"}
    context.update(featured_projects_context(cfg))
    return render(request, "website-development.html", context)


def real_estate(request):
    cfg = load_json("real_estate_featured_videos.json", {})
    return _submit_lead(request, "real-estate.html", "real_estate", featured_real_estate_videos=real_estate_video_cards(cfg))


def virtual_tours(request):
    rel = "img/project/virtualtour"
    files = _files_in_static_dir(rel, ".gif")
    cards = virtual_tour_cards(load_json("virtual_tours.json", {}), files, rel)
    return _submit_lead(request, "virtual-tours.html", "virtual_tours", virtual_tour_cards=cards,
        virtual_tour_grid_uses_gif=any(item.get("preview_is_gif") for item in cards),
        portfolio_gif_static_rel=rel, portfolio_section_title="Explore Sample Virtual Tours",
        portfolio_section_intro="Click to view live Virtual Tours below")


def digital_marketing(request):
    return _submit_lead(request, "digital-marketing.html", "digital_marketing")


def content_creation(request):
    context = content_creation_context(load_json("content_creation_portfolio.json", {}))
    return _submit_lead(request, "content-creation.html", "content_creation", **context)


def success_stories(request):
    data = load_json("case_studies.json", {})
    page = data.get("page", {}) if isinstance(data, dict) else {}
    studies = get_case_studies()
    categories = list(dict.fromkeys(item.get("category") for item in studies if item.get("category")))
    hero = next((item.get("hero_image_src") for item in studies if item.get("slug") == page.get("hero_featured_slug") and item.get("hero_image_src")), "")
    hero = hero or next((item.get("hero_image_src") for item in studies if item.get("hero_image_src")), "") or safe_http_url(page.get("hero_image_url"))
    return render(request, "success-stories.html", {"case_studies": studies, "case_study_categories": categories,
        "ss_hero_title": page.get("hero_title", "Real Results. Real Growth. Real Impact."),
        "ss_hero_subtitle": page.get("hero_subtitle", "Data-backed success stories from businesses that transformed their digital presence with AfriPixel."),
        "ss_hero_image_src": hero, "ss_hero_image_alt": page.get("hero_image_alt", "Analytics and growth metrics dashboard")})


def case_study_detail(request, slug):
    studies = get_case_studies()
    study = next((item for item in studies if item.get("slug") == slug), None)
    if not study:
        raise Http404
    return render(request, "case-studies/detail.html", {"study": study, "related_case_studies": [item for item in studies if item != study][:3]})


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


