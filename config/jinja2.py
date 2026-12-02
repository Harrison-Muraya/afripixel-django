"""Jinja bridge preserving existing Flask template helpers."""
from urllib.parse import urlencode, urlparse
from django.conf import settings
from django.contrib.messages import get_messages
from django.middleware.csrf import get_token
from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse
from django.utils.html import format_html
from jinja2 import Environment, pass_context, select_autoescape

_ROUTE_ARGS = {
    "case_study_detail": {"slug"}, "custom_system_detail": {"slug"}, "blog_post": {"slug"},
    "admin_reset_password": {"token"}, "admin_user_edit": {"user_id"}, "admin_user_reset_password": {"user_id"},
    "admin_lead_detail": {"lead_id"}, "admin_blog_edit": {"post_id"}, "admin_blog_delete": {"post_id"},
    "admin_seo_edit": {"item_id"}, "admin_redirect_edit": {"item_id"}, "preview_afripixel_flow": {"subpath"},
}


def _media_url(value):
    raw = str(value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        if "/static/" in parsed.path:
            return static(parsed.path.split("/static/", 1)[-1].lstrip("/"))
        if "/assets/" in parsed.path:
            return static(parsed.path.split("/assets/", 1)[-1].lstrip("/"))
        return raw
    if raw.startswith("//"):
        return ""
    if raw.startswith("/static/"):
        return static(raw[len("/static/"):])
    if raw.startswith("/assets/"):
        return static(raw[len("/assets/"):])
    if raw.startswith(settings.STATIC_URL):
        return raw
    if raw.startswith("/media/"):
        return settings.MEDIA_URL + raw[len("/media/"):]
    relative = raw.lstrip("/")
    if (settings.BASE_DIR / "static" / relative).is_file():
        return static(relative)
    if (settings.MEDIA_ROOT / relative).is_file():
        return settings.MEDIA_URL + relative
    return static(relative)


@pass_context
def url_for(context, endpoint, **kwargs):
    if endpoint == "static":
        return static(kwargs.pop("filename", ""))
    accepted = _ROUTE_ARGS.get(endpoint, set())
    path_kwargs = {key: value for key, value in kwargs.items() if key in accepted}
    query = {key: value for key, value in kwargs.items() if key not in accepted and value is not None and value != ""}
    try:
        path = reverse(endpoint, kwargs=path_kwargs or None)
    except NoReverseMatch:
        path = reverse(endpoint)
        query.update(path_kwargs)
    return f"{path}?{urlencode(query, doseq=True)}" if query else path


@pass_context
def csrf_input(context):
    request = context.get("request")
    return format_html('<input type="hidden" name="csrfmiddlewaretoken" value="{}">', get_token(request)) if request else ""


@pass_context
def get_flashed_messages(context, with_categories=False):
    request = context.get("request")
    if request is None:
        return []
    messages = list(get_messages(request))
    return [(message.level_tag, str(message)) for message in messages] if with_categories else [str(message) for message in messages]


def environment(**options):
    options.setdefault("autoescape", select_autoescape(["html", "htm", "xml"]))
    env = Environment(**options)
    env.globals.update(url_for=url_for, csrf_input=csrf_input, get_flashed_messages=get_flashed_messages)
    env.filters["media_url"] = _media_url
    return env

