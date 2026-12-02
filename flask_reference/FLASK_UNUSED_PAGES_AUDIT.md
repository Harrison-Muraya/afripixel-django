# Flask Website: Unused Pages and Templates Audit

**Audit date:** 2026-12-01  
**Scope:** Static source review of the project root, Flask application, templates, and first-party JavaScript. No application files, database, or dependencies were changed. This report is the only file created by the audit.

## Executive summary

- `app.py` is the Flask application entry point; `passenger_wsgi.py` loads and exports it for Passenger deployments. No Flask blueprints or separate route modules were found.
- **63 Jinja/HTML files** are present under `templates/`; **52 application route rules** are declared in `app.py` (53 URL rules when Flask's automatically added `/assets/<path:filename>` static rule is included).
- Static HTML discovery found **2 HTML files under `assets/`**, both belonging to TinyMCE demo/example assets rather than first-party website pages.
- The trace identified **7 template files with no active render path**. The strongest candidates for removal review are `templates/our-work.html` and the six disconnected/stale section templates listed below. No file should be removed based on this static audit alone.
- Admin pages are route-backed and used in authenticated workflows even though they are not in public navigation. Email templates are rendered by form-notification and auto-reply workflows.

## Project structure and entry points

- `app.py`: creates the Flask app (`static_folder="assets"`), declares all application routes, renders templates, and handles public, admin, email, sitemap, robots, favicon, redirect, and preview behavior.
- `passenger_wsgi.py`: imports `app.py` and exposes `application = wsgi.app` for Passenger. It is a deployment loader, not a separate Flask app.
- `templates/`: 63 HTML/Jinja files, including full-page templates, admin templates, email templates, partials, and a macro library.
- `assets/`: Flask static directory; includes CSS/JS/media and two standalone HTML files from TinyMCE.
- `data/`: JSON content/configuration used to populate pages and dynamic detail URLs (including case studies, custom systems, portfolio data, SEO defaults, and redirects).
- `scripts/`, `tests/`, `deploy/`, `instance/`, and `tmp/`: support/deployment/test/runtime material; no additional Flask route module or app factory was found in the source scan.

### Route accounting

There are 52 `@app.route` declarations in `app.py`. The preview handler has two URL rules, so these declarations correspond to 52 app-defined URL rules. Flask adds one static-file rule for the `assets/` directory, giving 53 URL rules before any deployment prefix is applied. No `Blueprint` construction or `register_blueprint` call was found.

Route families include:

- Utility: `/sitemap.xml`, `/robots.txt`, `/favicon.ico`, `/preview/afripixel-flow/` and its subpaths, `/legacy-routes`.
- Public pages: `/`, `/services`, `/work`, `/work/website-development`, `/work/real-estate`, `/work/virtual-tours`, `/work/digital-marketing`, `/work/content-creation`, `/work/success-stories`, `/work/success-stories/<slug>`, `/our-works`, `/ecommerce-websites`, `/corporate-websites`, `/custom-systems`, `/custom-systems/<slug>`, `/about`, `/contact`, `/blog`, `/blog/<slug>`.
- Admin/authentication: `/admin/login`, `/admin/logout`, `/admin/forgot-password`, `/admin/reset-password/<token>`, `/admin/change-password`, `/admin/users`, `/admin/users/new`, `/admin/users/<user_id>/edit`, `/admin/users/<user_id>/reset-password`, `/admin`, `/admin/google-reviews`, `/admin/leads`, `/admin/leads/<lead_id>`, `/admin/blog`, `/admin/blog/upload-image`, `/admin/blog/new`, `/admin/blog/<post_id>/edit`, `/admin/blog/<post_id>/delete`, `/admin/blog/categories`, `/admin/seo`, `/admin/seo/seed`, `/admin/seo/new`, `/admin/seo/<item_id>/edit`, `/admin/redirects`, `/admin/redirects/new`, `/admin/redirects/<item_id>/edit`, `/admin/redirects/import-json`.

The `/work` handler redirects to `/custom-systems` (301) and does not render a template. `/legacy-routes` redirects to `/` (301). Admin routes are protected by role decorators as applicable; reachable by direct URL does not mean publicly usable without authentication/authorization.

## Method and limits

The audit compared route decorators and `render_template()` calls in `app.py` with Jinja `{% extends %}`, `{% include %}`, `{% import %}`, and `{% from %}` references. It also reviewed navigation/form/link generation in templates and first-party JS references, including a data attribute used to load the live preview route. The email notification and auto-reply helpers use fixed template names. Case-study, custom-system, and blog detail routes use dynamic URL slugs but render fixed templates.

This was static source tracing, not a production crawl. Runtime configuration, database contents, external links, search-engine caches, and traffic analytics were not inspected. Consequently, “unused” below means **no current in-project render path was found**, not that no external visitor, deployment customization, or historical URL depends on the file.

## A. Actively used pages and templates

### Public route-backed pages

| Template | Route / usage |
| --- | --- |
| `templates/index.html` | `/` (`index`); includes the live home sections. |
| `templates/service.html` | `/services`; service links connect to portfolio and contact pages. |
| `templates/website-development.html` | `/work/website-development`; includes featured-project, GIF, and trust sections. |
| `templates/real-estate.html` | `/work/real-estate` GET/POST; inquiry form records leads and sends email. |
| `templates/virtual-tours.html` | `/work/virtual-tours` GET/POST; inquiry form records leads and sends email. |
| `templates/digital-marketing.html` | `/work/digital-marketing` GET/POST; includes reviews and a lead form. |
| `templates/content-creation.html` | `/work/content-creation` GET/POST; includes portfolio/trust sections and lead handling. |
| `templates/success-stories.html` | `/work/success-stories`; detail links are generated from configured case studies. |
| `templates/case-studies/detail.html` | `/work/success-stories/<slug>`; detail selection is data-driven. |
| `templates/our-works.html` | `/our-works`; linked from desktop/mobile site navigation and links to portfolio categories. |
| `templates/websites/ecommerce.html` | `/ecommerce-websites`; imports website macros. |
| `templates/websites/corporate.html` | `/corporate-websites`; imports website macros. |
| `templates/custom-systems/index.html` | `/custom-systems`; lists configured systems. |
| `templates/custom-systems/detail.html` | `/custom-systems/<slug>`; detail is data-driven. |
| `templates/about.html` | `/about`; linked from public navigation. |
| `templates/contact.html` | `/contact` GET/POST; lead and email workflow. |
| `templates/blog/index.html` | `/blog`; lists published database posts. |
| `templates/blog/post.html` | `/blog/<slug>`; renders published database post content. |

### Admin and authentication templates

All of these have direct render paths in `app.py`. Admin pages are intentionally outside public navigation and are reached through `/admin/login`, the role-specific admin sidebar, forms, and admin workflows.

- `templates/admin/base.html` — shared layout for authenticated admin pages.
- `templates/admin/login.html` — `/admin/login`.
- `templates/admin/forgot_password.html` — `/admin/forgot-password`.
- `templates/admin/reset_password.html` — `/admin/reset-password/<token>`.
- `templates/admin/change_password.html` — `/admin/change-password`.
- `templates/admin/dashboard.html` — `/admin`.
- `templates/admin/google_reviews.html` — `/admin/google-reviews`.
- `templates/admin/leads.html` and `templates/admin/lead_detail.html` — `/admin/leads` and `/admin/leads/<lead_id>`.
- `templates/admin/users_list.html` and `templates/admin/user_form.html` — user management routes under `/admin/users`.
- `templates/admin/blog_list.html`, `templates/admin/blog_form.html`, and `templates/admin/blog_categories.html` — blog management routes under `/admin/blog`.
- `templates/admin/seo_list.html` and `templates/admin/seo_form.html` — SEO management routes under `/admin/seo`.
- `templates/admin/redirects_list.html` and `templates/admin/redirect_form.html` — redirect management routes under `/admin/redirects`.

### Email templates

- `templates/emails/form-notification.html` — rendered by the form-notification helper for contact/service inquiry workflows.
- `templates/emails/form-auto-reply.html` — rendered by the visitor auto-reply helper for those workflows.

### Active shared fragments and macro

These files are used directly by active templates or through a live include/import chain:

- `templates/base.html` — inherited by public pages; contains desktop/mobile navigation and footer links.
- `templates/websites/_macros.html` — imported by both website portfolio pages.
- `templates/home/sections/_hero.html`, `_services.html`, `_impact.html`, `_featured-work.html`, `_process.html`, `_why-us.html`, `_faq.html`, and `_final-cta.html` — included by the live homepage in `templates/index.html`.
- `templates/shared/sections/_trusted-brands-and-logos.html` — included by the homepage and website-development page.
- `templates/shared/sections/_our-clients.html` — included by the live trusted-brands section.
- `templates/shared/sections/_client-logos-marquee.html` — included by live homepage/work sections and pages.
- `templates/shared/sections/_work-client-trust.html` — included by live service pages.
- `templates/shared/sections/_google-reviews.html` — included by digital marketing.
- `templates/shared/sections/_featured-projects.html` and `_portfolio-gif-items.html` — included by website development.
- `templates/shared/sections/_content-creation-portfolio.html` — included by content creation.

## B. Potentially unused templates

These files have no confirmed active render path from current route handlers. Confidence refers to the static finding that they are disconnected, not to the safety of deleting them.

| File path | Associated route | References found | Why it appears unused | Confidence |
| --- | --- | --- | --- | --- |
| `templates/our-work.html` | None currently. `/work` now redirects to `/custom-systems`. | Extends `base.html`; includes `_work-client-trust.html`, `_process.html`, and `_work-contact-cta.html`. `app.py` explicitly comments: “Hub retired in favor of /custom-systems; keep our-work.html for reference.” No `render_template()` or live navigation reference found. | The only explicit route associated with the former hub no longer renders it. This appears intentionally retained as a reference/legacy source, so confirm archival intent before considering removal. | High (unrendered); Low (removal intent) |
| `templates/home/sections/_client-logos-marquee.html` | None directly. | Includes `shared/sections/_client-logos-marquee.html`; no other reference found. | Wrapper is not included by an active template. Its shared child is used independently by current pages. | High |
| `templates/home/sections/_director-quote.html` | None. | No include/render/import reference found. | No route or active template includes this homepage fragment. | High |
| `templates/home/sections/_problem.html` | None. | No include/render/import reference found. | Not included by the current homepage or another active template. | High |
| `templates/home/sections/_solution.html` | None. | No include/render/import reference found. | Not included by the current homepage or another active template. | High |
| `templates/home/sections/_social-proof.html` | None. | No include/render/import reference found. | Not included by the current homepage or another active template. | High |
| `templates/shared/sections/_work-contact-cta.html` | None directly. | Included by `templates/our-work.html`, which is no longer rendered. No active caller found. | Its only discovered caller is the retired/reference-only work hub. | Medium-High |

**Strong candidates for a follow-up removal review:** `_problem.html`, `_solution.html`, `_social-proof.html`, `_director-quote.html`, and the unused home wrapper `home/sections/_client-logos-marquee.html`, because no in-project route or live caller was found. `our-work.html` and `_work-contact-cta.html` also appear inactive, but the source explicitly preserves the former for reference; treat those as archival decisions rather than routine cleanup.

## C. Orphaned or inaccessible pages/routes

### Orphaned templates

The seven entries in section B are orphaned from the active render graph. `templates/our-work.html` has a known historical association with `/work`, but no current route renders it. The active `_work-client-trust.html` fragment remains used elsewhere and is **not** considered orphaned merely because the stale template also includes it.

### Unlinked or indirect routes

- `/work` (`work`) is a live, direct-URL-compatible 301 redirect to `/custom-systems`. No active template reference to its endpoint was found. It may be retained for old links/bookmarks; it is a redirect endpoint, not an unused page template.
- `/legacy-routes` redirects to `/` and has no discovered in-project link. It is likely a compatibility route; no template is rendered.
- `/preview/afripixel-flow/` is not ordinary navigation, but `templates/home/sections/_featured-work.html` supplies it through `data-work-live-src` for the featured-work live preview. The route also accepts nested paths, so string-only URL searches do not reveal all behavior.
- `/admin/*` endpoints are intentionally absent from public navigation. Admin layout links and forms expose the workflow after authorization; login/reset links are available through direct URL/email. They are not considered orphan routes.
- `/sitemap.xml`, `/robots.txt`, and `/favicon.ico` are machine/browser endpoints; they do not correspond to HTML templates or normal navigation pages.

### Static HTML under `assets/`

| File path | Finding |
| --- | --- |
| `assets/plugins1/tinymce/plugins/example/dialog.html` | TinyMCE example plugin dialog, outside `templates/`. The Flask static rule can serve it directly. No first-party route or template reference was found. Treat as vendor/example content, not a site page. |
| `assets/plugins1/tinymce/themes/inlite/src/demo/html/demo.html` | TinyMCE Inlite demo HTML, outside `templates/`. The Flask static rule can serve it directly. No first-party reference was found. Treat as vendor/demo content, not a site page. |

Both static files may be exposed under `/plugins1/...` because `assets/` is Flask's static folder. They are not evidence of active website workflows; whether the bundled vendor distribution needs them was not established.

## D. Uncertain findings

- The two TinyMCE static HTML files are not first-party pages, but a bundled/vendor feature could load demo/example resources indirectly. Their removal status is uncertain without verifying deployed editor usage and the vendor package's expected files.
- Dynamic detail pages depend on JSON/database records: `/work/success-stories/<slug>`, `/custom-systems/<slug>`, and `/blog/<slug>`. Their set of concrete URLs varies with configured/published content; their shared templates are demonstrably active.
- Legacy URLs may receive traffic from external links, bookmarks, search indexes, or old deployments. Static source analysis cannot establish that a redirect is safe to remove.
- Template link presence does not establish that a route is reachable in a live deployment under the configured base path, and lack of a link does not establish lack of external use.

## Recommendations

1. Before removing any of the seven templates, confirm with the content/design owner whether the fragments are intentionally archived, and check version history or deployment-specific overrides. Start with the unreferenced home fragments; retain `our-work.html` if its explicit reference purpose still matters.
2. Check production access logs and analytics for `/work`, `/legacy-routes`, old work-page URLs, and the static TinyMCE demo paths. Preserve redirects where real traffic or SEO backlinks exist.
3. If cleanup is later approved, search deployment configuration, CMS/content records, external editor integrations, and any environment-specific code for dynamically assembled template paths; this audit found fixed render target names in the inspected Flask code.
4. Validate route availability and role access in the deployed environment, especially database-backed blog/admin pages and dynamic detail slugs. No runtime crawl or database inspection was performed for this audit.

## Confirmed findings vs assumptions

**Confirmed by source inspection:** one Flask app is created in `app.py`; Passenger loads it; no blueprints were found; there are 52 app route declarations and one Flask static route; `templates/` contains 63 HTML/Jinja files; 2 standalone static HTML files exist under TinyMCE assets; the seven section-B templates lack an active render path in the current source; `/work` redirects to `/custom-systems`; `/legacy-routes` redirects to `/`.

**Assumptions/limits:** a file with no in-project reference is probably unused in the current checked-in app, but could be used by untracked deployment code, an external system, or direct archival workflows. “Strong candidate” means review candidate only; this audit does not authorize or perform deletion.
