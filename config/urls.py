from django.urls import path
from urllib.parse import urlparse
from django.conf import settings
from django.conf.urls.static import static as serve_media

from apps.core import views as core_views
from apps.website import views as website_views
from apps.accounts import views as account_views
from apps.blog import admin_views as blog_admin_views
from apps.leads import admin_views as lead_admin_views
from apps.website import admin_views as website_admin_views

urlpatterns = [
    path("sitemap.xml", core_views.sitemap_xml, name="sitemap_xml"),
    path("robots.txt", core_views.robots_txt, name="robots_txt"),
    path("favicon.ico", core_views.favicon, name="favicon"),
    path("preview/afripixel-flow/", core_views.preview_afripixel_flow, {"subpath": ""}, name="preview_afripixel_flow"),
    path("preview/afripixel-flow/<path:subpath>", core_views.preview_afripixel_flow, name="preview_afripixel_flow"),
    path("", website_views.index, name="index"),
    path("services", website_views.services, name="services"),
    path("work", website_views.work, name="work"),
    path("work/website-development", website_views.website_development, name="website_development"),
    path("work/real-estate", website_views.real_estate, name="real_estate"),
    path("work/virtual-tours", website_views.virtual_tours, name="virtual_tours"),
    path("work/digital-marketing", website_views.digital_marketing, name="digital_marketing"),
    path("work/content-creation", website_views.content_creation, name="content_creation"),
    path("work/success-stories", website_views.success_stories, name="success_stories"),
    path("work/success-stories/<slug:slug>", website_views.case_study_detail, name="case_study_detail"),
    path("our-works", website_views.our_works, name="our_works"),
    path("ecommerce-websites", website_views.ecommerce_websites, name="ecommerce_websites"),
    path("corporate-websites", website_views.corporate_websites, name="corporate_websites"),
    path("custom-systems", website_views.custom_systems, name="custom_systems"),
    path("custom-systems/<slug:slug>", website_views.custom_system_detail, name="custom_system_detail"),
    path("about", website_views.about, name="about"),
    path("contact", website_views.contact, name="contact"),
    path("blog", website_views.blog_index, name="blog_index"),
    path("blog/<slug:slug>", website_views.blog_post, name="blog_post"),
    path("admin/login", account_views.admin_login, name="admin_login"),
    path("admin/logout", account_views.admin_logout, name="admin_logout"),
    path("admin/forgot-password", account_views.admin_forgot_password, name="admin_forgot_password"),
    path("admin/reset-password/<str:token>", account_views.admin_reset_password, name="admin_reset_password"),
    path("admin/change-password", account_views.admin_change_password, name="admin_change_password"),
    path("admin/users", account_views.admin_users, name="admin_users"),
    path("admin/users/new", account_views.admin_user_new, name="admin_user_new"),
    path("admin/users/<int:user_id>/edit", account_views.admin_user_edit, name="admin_user_edit"),
    path("admin/users/<int:user_id>/reset-password", account_views.admin_user_reset_password, name="admin_user_reset_password"),
    path("admin", account_views.admin_dashboard, name="admin_dashboard"),
    path("admin/google-reviews", account_views.admin_google_reviews, name="admin_google_reviews"),
    path("admin/leads", lead_admin_views.admin_leads, name="admin_leads"),
    path("admin/leads/<int:lead_id>", lead_admin_views.admin_lead_detail, name="admin_lead_detail"),
    path("admin/blog", blog_admin_views.admin_blog, name="admin_blog"),
    path("admin/blog/upload-image", blog_admin_views.admin_blog_upload_image, name="admin_blog_upload_image"),
    path("admin/blog/new", blog_admin_views.admin_blog_new, name="admin_blog_new"),
    path("admin/blog/<int:post_id>/edit", blog_admin_views.admin_blog_edit, name="admin_blog_edit"),
    path("admin/blog/<int:post_id>/delete", blog_admin_views.admin_blog_delete, name="admin_blog_delete"),
    path("admin/blog/categories", blog_admin_views.admin_blog_categories, name="admin_blog_categories"),
    path("admin/seo", website_admin_views.admin_seo, name="admin_seo"),
    path("admin/seo/seed", website_admin_views.admin_seo_seed, name="admin_seo_seed"),
    path("admin/seo/new", website_admin_views.admin_seo_new, name="admin_seo_new"),
    path("admin/seo/<int:item_id>/edit", website_admin_views.admin_seo_edit, name="admin_seo_edit"),
    path("admin/redirects", website_admin_views.admin_redirects, name="admin_redirects"),
    path("admin/redirects/new", website_admin_views.admin_redirect_new, name="admin_redirect_new"),
    path("admin/redirects/<int:item_id>/edit", website_admin_views.admin_redirect_edit, name="admin_redirect_edit"),
    path("admin/redirects/import-json", website_admin_views.admin_redirects_import_json, name="admin_redirects_import_json"),
    path("legacy-routes", core_views.legacy_routes_listing, name="legacy_routes_listing"),
]

if settings.DEBUG:
    media_prefix = urlparse(settings.MEDIA_URL).path or settings.MEDIA_URL
    script_prefix = settings.SITE_BASE_PATH.rstrip("/")
    if script_prefix and (media_prefix == script_prefix or media_prefix.startswith(script_prefix + "/")):
        media_prefix = media_prefix[len(script_prefix):] or "/"
    urlpatterns += serve_media(media_prefix, document_root=settings.MEDIA_ROOT)

