"""Session authentication and role checks for the legacy admin users."""
from functools import wraps
from django.contrib import messages
from django.db.utils import DatabaseError
from django.shortcuts import redirect
from django.urls import reverse
from .models import AdminUser

ROLE_LABELS = {"superadmin": "Super admin (full access)", "blog": "Blog editor only", "leads": "Leads manager only"}
ROLES = ("superadmin", "blog", "leads")


def current_admin(request):
    user_id = request.session.get("admin_user_id")
    if not user_id:
        return None
    try:
        return AdminUser.objects.get(id=user_id, is_active=True)
    except (AdminUser.DoesNotExist, ValueError, TypeError, DatabaseError):
        request.session.pop("admin_user_id", None)
        return None


def require_admin(role=None):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            user = current_admin(request)
            if not user:
                return redirect(f"{reverse('admin_login')}?next={request.path}")
            if role == "superadmin" and user.role != "superadmin":
                messages.error(request, "You do not have permission to view that page.")
                return redirect("admin_dashboard")
            if role == "blog" and user.role not in {"superadmin", "blog"}:
                messages.error(request, "You do not have permission to view that page.")
                return redirect("admin_dashboard")
            if role == "leads" and user.role not in {"superadmin", "leads"}:
                messages.error(request, "You do not have permission to view that page.")
                return redirect("admin_dashboard")
            request.admin_user = user
            request.session["admin_user"] = user.username
            request.session["admin_role"] = user.role
            request.session["admin_role_label"] = ROLE_LABELS.get(user.role, user.role)
            return view(request, *args, **kwargs)
        return wrapped
    return decorator
