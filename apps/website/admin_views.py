"""SEO and legacy redirect administration."""
import json
from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.accounts.auth import require_admin
from apps.website.models import LegacyRedirect, PageSeo


def _known_paths():
    paths = ["/", "/services", "/work/website-development", "/work/real-estate", "/work/virtual-tours", "/work/digital-marketing", "/work/content-creation", "/work/success-stories", "/our-works", "/ecommerce-websites", "/corporate-websites", "/custom-systems", "/about", "/contact", "/blog"]
    try:
        data = json.loads((Path(settings.BASE_DIR) / "data" / "page_seo_defaults.json").read_text(encoding="utf-8"))
        paths.extend(row.get("path", "") for row in data.get("pages", []) if row.get("path"))
    except (OSError, ValueError, TypeError):
        pass
    for filename, key in (("case_studies.json", "studies"), ("custom_systems.json", "systems")):
        try:
            data = json.loads((Path(settings.BASE_DIR) / "data" / filename).read_text(encoding="utf-8"))
            paths.extend(("/work/success-stories/" if key == "studies" else "/custom-systems/") + row["slug"] for row in data.get(key, []) if row.get("slug"))
        except (OSError, ValueError, TypeError):
            pass
    return sorted(set(paths))


def _path(value):
    value = (value or "").strip()
    if not value:
        return ""
    if not value.startswith("/"):
        value = "/" + value
    return value.rstrip("/") or "/"


def _redirect_target(value):
    value = (value or "").strip()
    if not value.startswith("/") or value.startswith("//") or "\\" in value:
        return ""
    return value


@require_admin("superadmin")
def admin_seo(request):
    entries = PageSeo.objects.order_by("path")
    present = set(entries.values_list("path", flat=True))
    return render(request, "admin/seo_list.html", {"entries": entries, "missing_paths": [p for p in _known_paths() if p not in present], "site_url": settings.SITE_URL})


@require_admin("superadmin")
def admin_seo_seed(request):
    if request.method != "POST":
        return redirect("admin_seo")
    overwrite = bool(request.POST.get("overwrite"))
    try:
        defaults = json.loads((Path(settings.BASE_DIR) / "data" / "page_seo_defaults.json").read_text(encoding="utf-8")).get("pages", [])
    except (OSError, ValueError, TypeError):
        defaults = []
    try:
        case_data = json.loads((Path(settings.BASE_DIR) / "data" / "case_studies.json").read_text(encoding="utf-8"))
        for study in case_data.get("studies", []):
            if isinstance(study, dict) and study.get("slug"):
                defaults.append({"path": "/work/success-stories/" + study["slug"], "title": (study.get("title") or "") + " Case Study | AfriPixel", "description": study.get("excerpt", "")})
    except (OSError, ValueError, TypeError):
        pass
    created = updated = 0
    for row in defaults:
        path = _path(row.get("path")) if isinstance(row, dict) else ""
        if not path:
            continue
        item, is_new = PageSeo.objects.get_or_create(path=path, defaults={"title": row.get("title", ""), "description": row.get("description", ""), "canonical_url": settings.SITE_URL + path, "updated_at": timezone.now()})
        if is_new:
            created += 1
        elif overwrite:
            item.title, item.description, item.canonical_url, item.updated_at = row.get("title", ""), row.get("description", ""), settings.SITE_URL + path, timezone.now()
            item.save()
            updated += 1
    messages.success(request, f"SEO seed complete: {created} created, {updated} updated.")
    return redirect("admin_seo")


def _seo_context(item=None):
    return {"item": item, "known_paths": _known_paths()}


@require_admin("superadmin")
def admin_seo_new(request):
    if request.method == "POST":
        path = _path(request.POST.get("path"))
        if not path or PageSeo.objects.filter(path=path).exists():
            messages.error(request, "Provide a unique page path.")
        else:
            PageSeo.objects.create(path=path, title=request.POST.get("title", "").strip(), description=request.POST.get("description", "").strip(), canonical_url=request.POST.get("canonical_url", "").strip() or settings.SITE_URL + path, og_title=request.POST.get("og_title", "").strip(), og_description=request.POST.get("og_description", "").strip(), og_image=request.POST.get("og_image", "").strip(), noindex=bool(request.POST.get("noindex")), updated_at=timezone.now())
            messages.success(request, "SEO entry created.")
            return redirect("admin_seo")
    return render(request, "admin/seo_form.html", _seo_context())


@require_admin("superadmin")
def admin_seo_edit(request, item_id):
    item = get_object_or_404(PageSeo, id=item_id)
    if request.method == "POST":
        item.path = _path(request.POST.get("path"))
        item.title = request.POST.get("title", "").strip()
        item.description = request.POST.get("description", "").strip()
        item.canonical_url = request.POST.get("canonical_url", "").strip() or settings.SITE_URL + item.path
        item.og_title = request.POST.get("og_title", "").strip()
        item.og_description = request.POST.get("og_description", "").strip()
        item.og_image = request.POST.get("og_image", "").strip()
        item.noindex = bool(request.POST.get("noindex"))
        item.updated_at = timezone.now()
        try:
            item.save()
            messages.success(request, "SEO entry updated.")
            return redirect("admin_seo")
        except IntegrityError:
            messages.error(request, "That path already has an SEO entry.")
    return render(request, "admin/seo_form.html", _seo_context(item))


def _legacy_json():
    try:
        data = json.loads((Path(settings.BASE_DIR) / "data" / "legacy_redirects.json").read_text(encoding="utf-8"))
        redirects = data.get("redirects", {}) if isinstance(data, dict) else {}
        if isinstance(redirects, dict):
            return [{"from_path": source, "to_path": target} for source, target in redirects.items()]
        return redirects if isinstance(redirects, list) else []
    except (OSError, ValueError, TypeError):
        return []


@require_admin("superadmin")
def admin_redirects(request):
    return render(request, "admin/redirects_list.html", {"entries": LegacyRedirect.objects.order_by("from_path"), "json_count": len(_legacy_json())})


def _redirect_context(item=None):
    return {"item": item}


@require_admin("superadmin")
def admin_redirect_new(request):
    if request.method == "POST":
        source, target = _path(request.POST.get("from_path")), _redirect_target(request.POST.get("to_path"))
        if not source or not target:
            messages.error(request, "Enter a source path and a safe internal destination path.")
        elif LegacyRedirect.objects.filter(from_path=source).exists():
            messages.error(request, "That source path already has a redirect.")
        else:
            LegacyRedirect.objects.create(from_path=source, to_path=target, note=request.POST.get("note", "").strip(), is_active=bool(request.POST.get("is_active")), updated_at=timezone.now())
            messages.success(request, "Redirect created.")
            return redirect("admin_redirects")
    return render(request, "admin/redirect_form.html", _redirect_context())


@require_admin("superadmin")
def admin_redirect_edit(request, item_id):
    item = get_object_or_404(LegacyRedirect, id=item_id)
    if request.method == "POST":
        source, target = _path(request.POST.get("from_path")), _redirect_target(request.POST.get("to_path"))
        if not source or not target:
            messages.error(request, "Enter a source path and a safe internal destination path.")
        else:
            item.from_path, item.to_path = source, target
            item.note = request.POST.get("note", "").strip()
            item.is_active = bool(request.POST.get("is_active"))
            item.updated_at = timezone.now()
            try:
                item.save()
                messages.success(request, "Redirect updated.")
                return redirect("admin_redirects")
            except IntegrityError:
                messages.error(request, "That source path already has a redirect.")
    return render(request, "admin/redirect_form.html", _redirect_context(item))


@require_admin("superadmin")
def admin_redirects_import_json(request):
    if request.method == "POST":
        created = 0
        for row in _legacy_json():
            if not isinstance(row, dict):
                continue
            source, target = _path(row.get("from_path")), _redirect_target(row.get("to_path"))
            if source and target:
                _, is_new = LegacyRedirect.objects.get_or_create(from_path=source, defaults={"to_path": target, "note": row.get("note", ""), "is_active": bool(row.get("is_active", True)), "updated_at": timezone.now()})
                created += int(is_new)
        messages.success(request, f"Imported {created} redirect(s) from the JSON file.")
    return redirect("admin_redirects")



