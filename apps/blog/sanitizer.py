"""Allowlist sanitizer and static/media URL normalization for legacy blog HTML."""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse
from django.conf import settings
from django.templatetags.static import static

_ALLOWED = {"p", "br", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "strong", "em", "b", "i", "blockquote", "a", "img", "figure", "figcaption", "div", "span", "code", "pre", "hr"}
_VOID = {"br", "img", "hr"}
_BLOCKED = {"script", "style", "iframe", "object", "embed", "svg", "math"}


def _media_source(value):
    raw = str(value or "").strip()
    if not raw or raw.startswith("//"):
        return ""
    if raw.startswith(("http://", "https://")):
        parsed = urlparse(raw)
        if "/static/" in parsed.path:
            return static(parsed.path.split("/static/", 1)[-1].lstrip("/"))
        if "/assets/" in parsed.path:
            return static(parsed.path.split("/assets/", 1)[-1].lstrip("/"))
        if "/media/" in parsed.path:
            return settings.MEDIA_URL + parsed.path.split("/media/", 1)[-1].lstrip("/")
        return raw
    if raw.startswith("/static/"):
        return static(raw[len("/static/"):])
    if raw.startswith("/assets/"):
        return static(raw[len("/assets/"):])
    if raw.startswith("/media/"):
        return settings.MEDIA_URL + raw[len("/media/"):]
    return static(raw.lstrip("/"))


class _Cleaner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.blocked = 0

    def handle_starttag(self, tag, attrs):
        if tag in _BLOCKED:
            self.blocked += 1
            return
        if self.blocked or tag not in _ALLOWED:
            return
        clean = []
        for key, value in attrs:
            if key not in {"href", "src", "alt", "title", "class", "target", "rel"} or value is None:
                continue
            if key == "src":
                value = _media_source(value)
                if not value:
                    continue
            if key == "href":
                parsed = urlparse(value.strip())
                if parsed.scheme and parsed.scheme.lower() not in {"https", "http", "mailto"}:
                    continue
                if value.strip().lower().startswith("//"):
                    continue
            clean.append(f' {key}="{escape(value, quote=True)}"')
        if tag == "a":
            clean.extend([' rel="noopener noreferrer"', ' target="_blank"'])
        self.parts.append("<" + tag + "".join(clean) + ">")

    def handle_endtag(self, tag):
        if tag in _BLOCKED:
            self.blocked = max(0, self.blocked - 1)
        elif not self.blocked and tag in _ALLOWED and tag not in _VOID:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.blocked:
            self.parts.append(escape(data))


def sanitize_blog_html(value):
    parser = _Cleaner()
    parser.feed(value or "")
    parser.close()
    return "".join(parser.parts)
