"""Blog publishing workflows mapped to Flask's existing tables."""
import re
import uuid
from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from apps.accounts.auth import require_admin
from apps.blog.models import BlogCategory, BlogPost


def _unique_slug(title, current_id=None):
    base = slugify(title)[:220] or "post"
    value, n = base, 2
    while BlogPost.objects.filter(slug=value).exclude(id=current_id).exists():
        value = f"{base[:210]}-{n}"
        n += 1
    return value


def _image_upload(upload):
    if not upload or upload.size > 8 * 1024 * 1024:
        return ""
    ext = Path(upload.name).suffix.lower()
    allowed = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp"}
    if ext not in allowed or upload.content_type not in {allowed[ext], "application/octet-stream"}:
        return ""
    header = upload.read(16)
    upload.seek(0)
    valid = ((ext in {".jpg", ".jpeg"} and header.startswith(b"\xff\xd8\xff")) or
             (ext == ".png" and header.startswith(b"\x89PNG\r\n\x1a\n")) or
             (ext == ".gif" and header[:6] in {b"GIF87a", b"GIF89a"}) or
             (ext == ".webp" and header[:4] == b"RIFF" and header[8:12] == b"WEBP"))
    if not valid:
        return ""
    folder = Path(settings.MEDIA_ROOT) / "blog"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    with (folder / name).open("wb") as destination:
        for chunk in upload.chunks():
            destination.write(chunk)
    return f"blog/{name}"


def _featured_from_form(request, existing=""):
    if request.POST.get("featured_remove") == "1":
        return ""
    uploaded = _image_upload(request.FILES.get("featured_file"))
    return uploaded or existing


def _editor_context(post, categories):
    return {"post": post, "categories": categories, "tinymce_api_key": getattr(settings, "TINYMCE_API_KEY", "")}


@require_admin("blog")
def admin_blog(request):
    return render(request, "admin/blog_list.html", {"posts": BlogPost.objects.order_by("-created_at")})


@require_admin("blog")
def admin_blog_upload_image(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required."}, status=405)
    path = _image_upload(request.FILES.get("file"))
    if not path:
        return JsonResponse({"error": "Invalid image file. Use JPEG, PNG, WebP, or GIF under 8 MB."}, status=400)
    return JsonResponse({"location": request.build_absolute_uri(settings.MEDIA_URL + path)})


@require_admin("blog")
def admin_blog_new(request):
    categories = BlogCategory.objects.order_by("name")
    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        if not title:
            messages.error(request, "Title is required.")
        else:
            status = request.POST.get("status") if request.POST.get("status") in {"draft", "published"} else "draft"
            now = timezone.now()
            image = _featured_from_form(request)
            post = BlogPost.objects.create(title=title, slug=_unique_slug(title), excerpt=request.POST.get("excerpt", "").strip(), content=request.POST.get("content", ""), featured_image=image, status=status, category_id=request.POST.get("category_id") or None, seo_title=request.POST.get("seo_title", "").strip(), seo_description=request.POST.get("seo_description", "").strip(), seo_keywords=request.POST.get("seo_keywords", "").strip(), canonical_url=request.POST.get("canonical_url", "").strip(), published_at=now if status == "published" else None, created_at=now, updated_at=now)
            messages.success(request, "Post created.")
            return redirect("admin_blog")
    return render(request, "admin/blog_form.html", _editor_context(None, categories))


@require_admin("blog")
def admin_blog_edit(request, post_id):
    post = get_object_or_404(BlogPost, id=post_id)
    categories = BlogCategory.objects.order_by("name")
    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        if not title:
            messages.error(request, "Title is required.")
        else:
            status = request.POST.get("status") if request.POST.get("status") in {"draft", "published"} else post.status
            post.title, post.slug = title, _unique_slug(title, post.id)
            post.excerpt = request.POST.get("excerpt", "").strip()
            post.content = request.POST.get("content", "")
            post.featured_image = _featured_from_form(request, post.featured_image)
            post.status = status
            category_id = request.POST.get("category_id") or ""
            post.category_id = int(category_id) if category_id.isdigit() else None
            post.seo_title = request.POST.get("seo_title", "").strip()
            post.seo_description = request.POST.get("seo_description", "").strip()
            post.seo_keywords = request.POST.get("seo_keywords", "").strip()
            post.canonical_url = request.POST.get("canonical_url", "").strip()
            if status == "published" and not post.published_at:
                post.published_at = timezone.now()
            post.updated_at = timezone.now()
            post.save()
            messages.success(request, "Post updated.")
            return redirect("admin_blog")
    return render(request, "admin/blog_form.html", _editor_context(post, categories))


@require_admin("blog")
def admin_blog_delete(request, post_id):
    if request.method != "POST":
        return redirect("admin_blog")
    get_object_or_404(BlogPost, id=post_id).delete()
    messages.success(request, "Post deleted.")
    return redirect("admin_blog")


@require_admin("blog")
def admin_blog_categories(request):
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        slug = slugify(name)[:140]
        if name and slug:
            if not BlogCategory.objects.filter(slug=slug).exists():
                BlogCategory.objects.create(name=name, slug=slug, created_at=timezone.now())
                messages.success(request, "Category added.")
            else:
                messages.error(request, "Category already exists.")
    return render(request, "admin/blog_categories.html", {"categories": BlogCategory.objects.order_by("name")})
