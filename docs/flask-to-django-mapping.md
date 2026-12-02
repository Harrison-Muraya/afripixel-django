# Flask to Django migration map

## Inventory and status

The Flask source defines 52 application route decorators. The Django URL configuration registers 52 named route patterns, including both preview path rules. All source route patterns have a Django handler. The Flask static endpoint is served through Django staticfiles.

The copied templates directory contains 63 HTML templates. All 63 compile under Django's Jinja2 backend. Two additional HTML files are TinyMCE vendor demo/example documents under static/plugins1; they are static vendor assets, not Flask page templates.

| Flask path | Django URL name | Implementation |
| --- | --- | --- |
| /sitemap.xml | sitemap_xml | Dynamic public, JSON, and available blog URLs |
| /robots.txt | robots_txt | Public response |
| /favicon.ico | favicon | Source-compatible local file lookup |
| /preview/afripixel-flow/ | preview_afripixel_flow | Fixed-origin HTML preview proxy |
| /preview/afripixel-flow/<path:subpath> | preview_afripixel_flow | Fixed-origin HTML preview proxy |
| / | index | Public home page |
| /services | services | Public service page |
| /work | work | Permanent redirect to custom systems |
| /work/website-development | website_development | Featured project context |
| /work/real-estate | real_estate | Page and lead form |
| /work/virtual-tours | virtual_tours | Page, tour gallery, and lead form |
| /work/digital-marketing | digital_marketing | Page and lead form |
| /work/content-creation | content_creation | Page, video gallery, and lead form |
| /work/success-stories | success_stories | JSON-backed case studies |
| /work/success-stories/<slug> | case_study_detail | Dynamic case study |
| /our-works | our_works | Work hub |
| /ecommerce-websites | ecommerce_websites | JSON-backed portfolio |
| /corporate-websites | corporate_websites | JSON-backed portfolio |
| /custom-systems | custom_systems | JSON-backed systems |
| /custom-systems/<slug> | custom_system_detail | Dynamic system detail |
| /about | about | Public about page |
| /contact | contact | Page and lead form |
| /blog | blog_index | Published posts and categories |
| /blog/<slug> | blog_post | Published post with sanitized rich text |
| /admin/login | admin_login | Existing admin table and Werkzeug hash verification |
| /admin/logout | admin_logout | CSRF-protected POST |
| /admin/forgot-password | admin_forgot_password | Token reset email |
| /admin/reset-password/<token> | admin_reset_password | Token validation and password update |
| /admin/change-password | admin_change_password | Authenticated password update |
| /admin/users | admin_users | Superadmin user listing |
| /admin/users/new | admin_user_new | Superadmin user creation |
| /admin/users/<id>/edit | admin_user_edit | Superadmin user editing |
| /admin/users/<id>/reset-password | admin_user_reset_password | Superadmin reset link |
| /admin | admin_dashboard | Role-aware dashboard |
| /admin/google-reviews | admin_google_reviews | Google Places status and cache refresh |
| /admin/leads | admin_leads | Filters, pagination, and CSV export |
| /admin/leads/<id> | admin_lead_detail | Lead status and notes |
| /admin/blog | admin_blog | Blog management |
| /admin/blog/upload-image | admin_blog_upload_image | Validated image upload |
| /admin/blog/new | admin_blog_new | Blog post creation |
| /admin/blog/<id>/edit | admin_blog_edit | Blog post editing |
| /admin/blog/<id>/delete | admin_blog_delete | POST-only deletion |
| /admin/blog/categories | admin_blog_categories | Category creation/list |
| /admin/seo | admin_seo | SEO entry listing |
| /admin/seo/seed | admin_seo_seed | Import SEO defaults |
| /admin/seo/new | admin_seo_new | SEO entry creation |
| /admin/seo/<id>/edit | admin_seo_edit | SEO entry editing |
| /admin/redirects | admin_redirects | Redirect listing |
| /admin/redirects/new | admin_redirect_new | Redirect creation |
| /admin/redirects/<id>/edit | admin_redirect_edit | Redirect editing |
| /admin/redirects/import-json | admin_redirects_import_json | Import internal JSON redirects |
| /legacy-routes | legacy_routes_listing | Permanent redirect to home |

## Discovery notes

The source repository contained FLASK_UNUSED_PAGES_AUDIT.md; the other requested audit/plan files (FLASK_PROJECT_HEALTH_AUDIT.md, FLASK_UNUSED_RESOURCES_VERIFICATION.md, and FLASK_IMPROVEMENT_IMPLEMENTATION_PLAN.md) were not present. The available audit identifies seven disconnected template files; all templates were retained in this conversion for review/reference.

The Flask requirements listed Flask, Flask-SQLAlchemy, Flask-Sitemap, SQLAlchemy, Werkzeug, Jinja2, MarkupSafe, PyMySQL, and python-dotenv. The Django runtime replaces the Flask/SQLAlchemy/Sitemap layers with Django and retains Jinja2, MarkupSafe, Werkzeug (for existing password-hash compatibility), PyMySQL, and python-dotenv. The old requirements also list ImageIO, imageio-ffmpeg, NumPy, Pillow, pypdf, and related packages; repository Python-source searches found no imports of those modules. They were not added to the web runtime dependency set. Recheck external scripts before removing them from any separately managed environment.
## Template and asset handling

The copied Jinja templates retain the existing visual markup. The bridge provides Flask-style url_for behavior, request aliases, flash messages, media URLs, and CSRF inputs. Static assets and data JSON are copied into static/ and data/. Production serving still needs collectstatic and staging checks.

## Database and application boundaries

Unmanaged model mappings are provided for the existing lead, blog_category, blog_post, page_seo, legacy_redirect, and admin_user tables. The admin uses the current role values and verifies existing Werkzeug password hashes. Django signed-cookie sessions avoid a required Django session table. The ignored local .env now points at the same MySQL database configuration as Flask; this configuration change has not opened a database connection or run migrations.

Login failures, password reset requests, and invalid reset-token attempts are throttled with hashed client keys in Django's cache. The bundled cache is process-local for development; configure shared cache storage before using multiple production workers so limits apply consistently.

## Verification performed

- Django system check passes.
- Seventeen database-independent tests pass: public route responses and redirects, template compilation, form CSRF coverage, rich-text sanitization, case-study and blog SEO/schema output, sitemap noindex filtering, authentication throttling, Passenger subpath URLs, styled email rendering, custom-system media fallbacks, and legacy /assets/ blog image URLs.
- A separate inventory check found 52 Flask route decorators, 52 named Django route patterns (51 distinct names because the preview path variants share one name), and no unresolved template URL names. All 2,286 source static assets match the Django static copy by path and file size.
- All public route pages tested returned 200; retired and legacy redirects returned 301.
- A static comparison of 16 public routes using isolated Flask in-memory SQLite and Django clients returned matching HTTP statuses and matching rendered non-script page text; remaining DOM differences are CSRF fields and database-backed SEO metadata.
- Authentication CRUD, database-backed workflows, external preview requests, outbound email, live Google Places requests, static delivery, shared production cache behavior, and visual parity remain to be verified on staging.

## Follow-up before cutover

1. Create and review a backup and rollback plan for a non-production copy of the Flask database.
2. Verify field lengths, nullability, date handling, indexes, and foreign-key behavior against the actual schema.
3. Test admin roles, password reset, blog CRUD/uploads, leads, SEO, and redirects on staging.
4. Compare page appearance and responsive behavior against the live Flask site.
5. Verify email, Google Places API, preview proxy, collectstatic, and cPanel Passenger configuration on staging.
6. Request approval before connecting to production or switching live traffic.
