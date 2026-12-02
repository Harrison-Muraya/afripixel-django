"""Admin account and dashboard workflows using the existing admin_user table."""
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.db.models import Count
from django.db.utils import DatabaseError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from werkzeug.security import check_password_hash, generate_password_hash

from apps.accounts.auth import ROLE_LABELS, ROLES, current_admin, require_admin
from apps.accounts.models import AdminUser
from apps.accounts.rate_limit import (
    LOGIN_MAX_FAILURES, RESET_REQUEST_MAX_FAILURES, RESET_TOKEN_MAX_FAILURES,
    clear_failures, is_limited, record_failure,
)
from apps.blog.models import BlogPost
from apps.leads.models import Lead
from apps.website.models import PageSeo


def _safe_next(request):
    candidate = request.GET.get("next") or request.POST.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return candidate
    return ""


def admin_login(request):
    if current_admin(request):
        return redirect("admin_dashboard")
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        if is_limited("login", request, username, LOGIN_MAX_FAILURES):
            messages.error(request, "Too many sign-in attempts. Please wait before trying again.")
            return render(request, "admin/login.html", status=429)
        password = request.POST.get("password") or ""
        storage_ready = True
        try:
            user = AdminUser.objects.filter(username=username, is_active=True).first()
        except DatabaseError:
            user = None
            storage_ready = False
            messages.error(request, "Admin storage is not available. Configure the legacy database before using the dashboard.")
        valid = False
        if user:
            try:
                valid = check_password_hash(user.password_hash, password)
            except (TypeError, ValueError):
                valid = False
        if valid:
            clear_failures("login", request, username)
            request.session.cycle_key()
            request.session["admin_user_id"] = user.id
            request.session["admin_user"] = user.username
            request.session["admin_role"] = user.role
            request.session["admin_role_label"] = ROLE_LABELS.get(user.role, user.role)
            return redirect(_safe_next(request) or "admin_dashboard")
        record_failure("login", request, username)
        if storage_ready:
            messages.error(request, "Invalid credentials.")
    return render(request, "admin/login.html")


@require_POST
def admin_logout(request):
    request.session.flush()
    return redirect("admin_login")


def admin_forgot_password(request):
    if current_admin(request):
        return redirect("admin_dashboard")
    if request.method == "POST":
        if is_limited("reset_request", request, threshold=RESET_REQUEST_MAX_FAILURES):
            messages.error(request, "Too many reset requests. Please wait before trying again.")
            return render(request, "admin/forgot_password.html", status=429)
        ident = (request.POST.get("identifier") or "").strip()
        try:
            lookup = {"email__iexact": ident} if "@" in ident else {"username__iexact": ident}
            user = AdminUser.objects.filter(is_active=True, **lookup).first()
            if user and user.email:
                user.reset_token = secrets.token_urlsafe(32)
                user.reset_token_expires = timezone.now() + timedelta(hours=2)
                user.updated_at = timezone.now()
                user.save(update_fields=["reset_token", "reset_token_expires", "updated_at"])
                reset_url = request.build_absolute_uri(reverse("admin_reset_password", kwargs={"token": user.reset_token}))
                send_mail("AfriPixel password reset", f"Use this link to reset your password: {reset_url}", settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
        except DatabaseError:
            messages.error(request, "Password reset is unavailable until the legacy database is configured.")
            return render(request, "admin/forgot_password.html", status=503)
        record_failure("reset_request", request)
        messages.success(request, "If an account exists, a reset link was sent to the email on file.")
        return redirect("admin_login")
    return render(request, "admin/forgot_password.html")


def admin_reset_password(request, token):
    if current_admin(request):
        return redirect("admin_dashboard")
    if is_limited("reset_token", request, threshold=RESET_TOKEN_MAX_FAILURES):
        messages.error(request, "Too many reset attempts. Please wait before trying again.")
        return render(request, "admin/reset_password.html", {"token": token}, status=429)
    try:
        user = AdminUser.objects.filter(reset_token=token, is_active=True).first()
    except DatabaseError:
        user = None
    if not user or not user.reset_token_expires or user.reset_token_expires < timezone.now():
        record_failure("reset_token", request)
        messages.error(request, "This reset link is invalid or has expired.")
        return redirect("admin_forgot_password")
    if request.method == "POST":
        password, confirm = request.POST.get("password", ""), request.POST.get("password_confirm", "")
        if len(password) < 8 or password != confirm:
            record_failure("reset_token", request)
            messages.error(request, "Use a password of at least 8 characters and make sure both entries match.")
        else:
            user.password_hash = generate_password_hash(password)
            user.reset_token = ""
            user.reset_token_expires = None
            user.updated_at = timezone.now()
            user.save(update_fields=["password_hash", "reset_token", "reset_token_expires", "updated_at"])
            clear_failures("reset_token", request)
            messages.success(request, "Password updated. You can sign in now.")
            return redirect("admin_login")
    return render(request, "admin/reset_password.html", {"token": token})


@require_admin()
def admin_change_password(request):
    user = request.admin_user
    if request.method == "POST":
        current, password, confirm = (request.POST.get(k, "") for k in ("current_password", "password", "password_confirm"))
        if not check_password_hash(user.password_hash, current):
            messages.error(request, "Current password is incorrect.")
        elif len(password) < 8 or password != confirm:
            messages.error(request, "Use a password of at least 8 characters and make sure both entries match.")
        else:
            user.password_hash = generate_password_hash(password)
            user.updated_at = timezone.now()
            user.save(update_fields=["password_hash", "updated_at"])
            messages.success(request, "Password changed successfully.")
            return redirect("admin_dashboard")
    return render(request, "admin/change_password.html")


@require_admin("superadmin")
def admin_users(request):
    return render(request, "admin/users_list.html", {"users": AdminUser.objects.order_by("username"), "role_labels": ROLE_LABELS})


@require_admin("superadmin")
def admin_user_new(request):
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        role = request.POST.get("role") or "blog"
        if not username or len(password) < 8 or role not in ROLES:
            messages.error(request, "Enter a username, valid role, and password with at least 8 characters.")
        elif AdminUser.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
        else:
            AdminUser.objects.create(username=username, email=(request.POST.get("email") or "").strip(), password_hash=generate_password_hash(password), role=role, is_active=bool(request.POST.get("is_active")), created_at=timezone.now(), updated_at=timezone.now())
            messages.success(request, "User created.")
            return redirect("admin_users")
    return render(request, "admin/user_form.html", {"user": None, "roles": ROLES, "role_labels": ROLE_LABELS})


@require_admin("superadmin")
def admin_user_edit(request, user_id):
    user = get_object_or_404(AdminUser, id=user_id)
    if request.method == "POST":
        user.email = (request.POST.get("email") or "").strip()
        user.role = request.POST.get("role") if request.POST.get("role") in ROLES else user.role
        user.is_active = bool(request.POST.get("is_active"))
        password = request.POST.get("password") or ""
        if password and len(password) < 8:
            messages.error(request, "Password must have at least 8 characters.")
        else:
            if password:
                user.password_hash = generate_password_hash(password)
            user.updated_at = timezone.now()
            user.save()
            messages.success(request, "User updated.")
            return redirect("admin_users")
    return render(request, "admin/user_form.html", {"user": user, "roles": ROLES, "role_labels": ROLE_LABELS})


@require_admin("superadmin")
def admin_user_reset_password(request, user_id):
    user = get_object_or_404(AdminUser, id=user_id)
    if request.method != "POST":
        return redirect("admin_user_edit", user_id=user.id)
    user.reset_token = secrets.token_urlsafe(32)
    user.reset_token_expires = timezone.now() + timedelta(hours=2)
    user.updated_at = timezone.now()
    user.save(update_fields=["reset_token", "reset_token_expires", "updated_at"])
    if user.email:
        reset_url = request.build_absolute_uri(reverse("admin_reset_password", kwargs={"token": user.reset_token}))
        send_mail("AfriPixel password reset", f"Use this link to reset your password: {reset_url}", settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
        messages.success(request, f"Password reset email sent to {user.email}.")
    else:
        messages.error(request, "No email address is on file for this user.")
    return redirect("admin_user_edit", user_id=user.id)


@require_admin()
def admin_dashboard(request):
    counts = {"total_leads": 0, "new_leads": 0, "published_posts": 0, "seo_entries": 0, "recent_leads": []}
    try:
        counts["total_leads"] = Lead.objects.count()
        counts["new_leads"] = Lead.objects.filter(status="new").count()
        counts["recent_leads"] = Lead.objects.order_by("-created_at")[:8]
    except DatabaseError:
        pass
    try:
        counts["published_posts"] = BlogPost.objects.filter(status="published").count()
    except DatabaseError:
        pass
    try:
        counts["seo_entries"] = PageSeo.objects.count()
    except DatabaseError:
        pass
    return render(request, "admin/dashboard.html", counts)


@require_admin("superadmin")
def admin_google_reviews(request):
    from apps.integrations.google_reviews import debug_status
    refresh = request.GET.get("refresh") == "1"
    if refresh:
        messages.success(request, "Google reviews cache cleared and data refreshed.")
    return render(request, "admin/google_reviews.html", {
        "status": debug_status(refresh=refresh),
        "public_test_url": reverse("digital_marketing") + "#google-reviews",
    })




