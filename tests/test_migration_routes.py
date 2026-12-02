"""Database-independent checks for the Django migration foundation."""
import json
import re
import urllib.parse
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.template import engines
from django.test import Client, RequestFactory, SimpleTestCase, override_settings
from apps.accounts.rate_limit import clear_failures, is_limited, record_failure
from apps.blog.sanitizer import sanitize_blog_html


class MigratedPublicRoutesTests(SimpleTestCase):
    def test_public_pages_render(self):
        paths = [
            "/", "/services", "/our-works", "/ecommerce-websites", "/corporate-websites",
            "/custom-systems", "/custom-systems/ticketing-system", "/about",
            "/contact", "/blog", "/robots.txt", "/sitemap.xml", "/favicon.ico", "/admin/login",
            "/admin/forgot-password",
        ]
        client = Client()
        for path in paths:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST="localhost")
                self.assertEqual(response.status_code, 200, response.content[:300])

    def test_removed_work_pages_redirect(self):
        client = Client()
        paths = [
            "/work/website-development", "/work/real-estate",
            "/work/virtual-tours", "/work/digital-marketing",
            "/work/content-creation", "/work/success-stories",
            "/work/success-stories/lekha-trading",
        ]
        for path in paths:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST="localhost")
                self.assertEqual(response.status_code, 301)
                self.assertEqual(response["Location"], "/our-works")

    def test_retired_and_legacy_paths_redirect(self):
        client = Client()
        for path in ("/work", "/about-us", "/legacy-routes"):
            with self.subTest(path=path):
                self.assertEqual(client.get(path, HTTP_HOST="localhost").status_code, 301)

    def test_contact_form_contains_csrf_input(self):
        response = Client().get("/contact", HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="csrfmiddlewaretoken"', response.content)

    def test_all_copied_templates_compile(self):
        root = Path(__file__).resolve().parents[1] / "templates"
        files = list(root.rglob("*.html"))
        self.assertEqual(len(files), 56)
        for path in files:
            with self.subTest(template_bom=path.relative_to(root)):
                self.assertFalse(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        engine = engines["jinja2"]
        for path in files:
            with self.subTest(template=path.relative_to(root)):
                engine.get_template(path.relative_to(root).as_posix())

    def test_admin_logout_requires_csrf_protected_post(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.get("/admin/logout", HTTP_HOST="localhost").status_code, 405)
        self.assertEqual(client.post("/admin/logout", HTTP_HOST="localhost").status_code, 403)
        login = client.get("/admin/login", HTTP_HOST="localhost")
        self.assertEqual(login.status_code, 200)
        token = client.cookies["csrftoken"].value
        response = client.post("/admin/logout", HTTP_HOST="localhost", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 302)

    def test_all_post_forms_include_csrf_input(self):
        root = Path(__file__).resolve().parents[1] / "templates"
        form_pattern = re.compile(r"<form\b([^>]*)>(.*?)</form\s*>", re.I | re.S)
        method_pattern = re.compile(r"\bmethod\s*=\s*['\"]?post\b", re.I)
        failures = []
        for path in root.rglob("*.html"):
            source = path.read_text(encoding="utf-8")
            for attributes, body in form_pattern.findall(source):
                if method_pattern.search(attributes) and "csrf_input" not in body:
                    failures.append(str(path.relative_to(root)))
        self.assertEqual(failures, [])

    def test_legacy_assets_image_urls_are_preserved_under_subpath(self):
        from apps.blog.sanitizer import sanitize_blog_html
        from config.jinja2 import _media_url
        with override_settings(SITE_BASE_PATH="/afripixel", STATIC_URL="/afripixel/assets/"):
            sanitized = sanitize_blog_html('<img src="/assets/img/blog/legacy.png" alt="Legacy">')
            filtered = _media_url("https://example.test/assets/img/blog/legacy.png")
        self.assertIn('src="/afripixel/assets/img/blog/legacy.png"', sanitized)
        self.assertEqual(filtered, "/afripixel/assets/img/blog/legacy.png")

    def test_blog_structured_data_contains_article_and_breadcrumbs(self):
        from datetime import datetime
        from types import SimpleNamespace
        from apps.core.context_processors import _schema_for_request
        request = RequestFactory().get("/blog/sample-post")
        request.endpoint = "blog_post"
        request.view_args = {"slug": "sample-post"}
        category = SimpleNamespace(name="Guides")
        post = SimpleNamespace(
            slug="sample-post", title="Sample Post", seo_description="A useful guide.",
            excerpt="Excerpt.", published_at=datetime(2026, 1, 1),
            created_at=datetime(2026, 1, 1), updated_at=datetime(2026, 2, 1),
            featured_image="blog/sample.webp", category=category,
        )
        with override_settings(SITE_URL="https://example.test", SITE_BASE_PATH=""):
            schema = _schema_for_request(
                request, {"title": "Sample Post | AfriPixel", "description": "A useful guide."},
                post=post, default_image="https://example.test/assets/logo.png",
            )
        graph = schema["@graph"]
        article = next(item for item in graph if item.get("@type") == "BlogPosting")
        self.assertEqual(article["headline"], "Sample Post")
        self.assertEqual(article["articleSection"], "Guides")
        self.assertEqual(article["datePublished"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(article["image"], ["https://example.test/assets/blog/sample.webp"])
        self.assertTrue(any(item.get("@type") == "BreadcrumbList" for item in graph))

    def test_blog_rich_text_sanitizer_removes_active_content(self):
        result = sanitize_blog_html('<p>Safe <strong>text</strong></p><script>alert(1)</script><img src=x onerror=alert(1)><a href="javascript:alert(1)">click</a>')
        self.assertIn("<strong>text</strong>", result)
        self.assertNotIn("<script", result)
        self.assertNotIn("onerror", result)
        self.assertNotIn("javascript:", result)

    def test_custom_system_video_poster_uses_system_image_fallbacks(self):
        from apps.website.views import get_custom_systems
        systems = get_custom_systems()
        item = next(row for row in systems if row["slug"] == "ticketing-system")
        self.assertIn("/assets/img/custom-systems/ticketing-system/hero.jpg", item["video"]["poster_src"])

    @override_settings(SITE_BASE_PATH="/afripixel", FORCE_SCRIPT_NAME="/afripixel", STATIC_URL="/afripixel/assets/", MEDIA_URL="/afripixel/media/", SITE_URL="https://example.test", ALLOWED_HOSTS=["example.test"])
    def test_password_reset_email_uses_mounted_subpath(self):
        cache.clear()
        user = SimpleNamespace(email="admin@example.test", reset_token="", reset_token_expires=None)
        user.save = lambda **kwargs: None
        with patch("apps.accounts.views.current_admin", return_value=None), \
             patch("apps.accounts.views.AdminUser.objects.filter") as query, \
             patch("apps.accounts.views.send_mail") as send_mail:
            query.return_value.first.return_value = user
            response = Client().post(
                "/admin/forgot-password", {"identifier": user.email}, HTTP_HOST="example.test",
            )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/afripixel/admin/reset-password/", send_mail.call_args.args[1])

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        MAIL_TO="ops@example.test", MAIL_CC="", DEFAULT_FROM_EMAIL="web@example.test",
    )
    def test_lead_notifications_render_styled_staff_and_auto_reply_emails(self):
        from apps.notifications.email import send_lead_notifications
        send_lead_notifications(
            "contact", "/contact",
            {"name": "Amina", "email": "client@example.test", "message": "New project"},
        )
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[0].subject, "[AfriPixel] New General Contact Inquiry")
        self.assertEqual(mail.outbox[0].to, ["ops@example.test"])
        self.assertIn("New project", mail.outbox[0].body)
        self.assertTrue(any("text/html" in item.mimetype for item in mail.outbox[0].alternatives))
        self.assertEqual(mail.outbox[1].to, ["client@example.test"])
        self.assertIn("within 24 hours", mail.outbox[1].body)

    @override_settings(SITE_BASE_PATH="/afripixel", FORCE_SCRIPT_NAME="/afripixel", STATIC_URL="/afripixel/assets/", MEDIA_URL="/afripixel/media/", SITE_URL="https://example.test", ALLOWED_HOSTS=["example.test"])
    def test_public_pages_support_configured_subpath(self):
        response = Client().get("/about", HTTP_HOST="example.test")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"https://example.test/afripixel/about", response.content)
        self.assertIn(b'href="/afripixel/about"', response.content)
        self.assertIn(b'class="is-active"' , response.content)
        self.assertIn(b"/afripixel/assets/css/revamp.css", response.content)
        old_path = Client().get("/about-us", HTTP_HOST="example.test")
        self.assertEqual(old_path.status_code, 301)
        self.assertEqual(old_path["Location"], "/afripixel/about")

    def test_sitemap_omits_noindex_paths(self):
        with patch("apps.core.views._noindex_paths", return_value={"/about"}):
            response = Client().get("/sitemap.xml", HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 200)
        root = ElementTree.fromstring(response.content)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        paths = {
            urllib.parse.urlparse(node.text).path
            for node in root.findall("sm:url/sm:loc", ns)
        }
        self.assertNotIn("/about", paths)
        self.assertIn("/services", paths)
        self.assertIn("/our-works", paths)
        self.assertIn("/blog", paths)
        for removed_path in (
            "/work/website-development", "/work/real-estate",
            "/work/virtual-tours", "/work/digital-marketing",
            "/work/content-creation", "/work/success-stories",
        ):
            self.assertNotIn(removed_path, paths)

    def test_login_route_throttles_repeated_bad_credentials(self):
        from apps.accounts.rate_limit import LOGIN_MAX_FAILURES
        cache.clear()
        client = Client()
        with patch("apps.accounts.views.AdminUser.objects.filter") as query:
            query.return_value.first.return_value = None
            for _ in range(LOGIN_MAX_FAILURES):
                response = client.post(
                    "/admin/login", {"username": "audit-user", "password": "wrong"},
                    HTTP_HOST="localhost",
                )
                self.assertEqual(response.status_code, 200)
            response = client.post(
                "/admin/login", {"username": "audit-user", "password": "wrong"},
                HTTP_HOST="localhost",
            )
        self.assertEqual(response.status_code, 429)

    def test_authentication_failure_throttle_uses_cache(self):
        cache.clear()
        request = RequestFactory().post("/admin/login", REMOTE_ADDR="192.0.2.8")
        scope, identity = "login-test", "editor@example.test"
        self.assertFalse(is_limited(scope, request, identity, threshold=2))
        record_failure(scope, request, identity)
        self.assertFalse(is_limited(scope, request, identity, threshold=2))
        record_failure(scope, request, identity)
        self.assertTrue(is_limited(scope, request, identity, threshold=2))
        clear_failures(scope, request, identity)
        self.assertFalse(is_limited(scope, request, identity, threshold=2))
