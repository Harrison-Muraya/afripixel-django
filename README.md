# AfriPixel Django Conversion

This is an isolated Django conversion workspace. The source Flask repository remains unchanged; a reference copy is in flask_reference/.

## Current migration status

- All 52 Flask route decorators have corresponding Django route patterns, including the fixed-origin preview endpoint and legacy redirects.
- All 63 copied HTML templates compile under Django's Jinja2 backend.
- Public pages, JSON-backed portfolio pages, contact and lead forms, blog display and administration, custom admin authentication and roles, SEO/schema, redirects, Google Places reviews, and cache-backed auth throttles have Django implementations.
- The Django system check and seventeen database-independent migration tests pass, including SEO, sitemap, authentication-throttle, subpath, styled email, password-reset URL, custom-system poster, blog structured-data, and all POST-form CSRF checks, and legacy asset URL checks.
- Source media and static assets, JSON content, templates, and reference copies are retained in this folder.
- No original files were modified. No production database was opened, connected, or migrated.

This conversion is not ready to replace the live Flask deployment. Data-backed views use unmanaged mappings to the existing Flask tables. Admin CRUD, lead submissions, published blog data, email delivery, Google Places, static serving, and visual parity need verification against a backed-up staging copy.

## Local development

Use Python 3.11 for the deployment baseline. Install dependencies from requirements/development.txt, copy .env.example to .env, then run:

    python manage.py check
    python manage.py test tests.test_migration_routes
    python manage.py runserver

The ignored local .env is configured to use the same MySQL database settings as the Flask app. Mapped business tables are intentionally unmanaged, so Django does not create or migrate them. Database-backed views will read that shared database, and admin or lead workflows can write to it; confirm it is a local development database and back it up before testing writes.

## Deployment preparation

See docs/django-deployment.md. The source host uses CloudLinux Passenger at the /afripixel subpath and Python 3.11; the migration supports this through SITE_BASE_PATH, but staging configuration has not been applied. The cPanel entry point is passenger_wsgi.py; config.wsgi loads production settings. Production static assets must be collected into the configured static root.

Do not point this project at the production database or switch the live site until table mappings, account workflows, uploads, email, static delivery, route behavior, and visual parity pass on staging and a rollback plan is approved.
