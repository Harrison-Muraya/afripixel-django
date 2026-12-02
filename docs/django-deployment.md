# Django staging and deployment

## Staging first

1. Keep Flask serving production traffic while validating this project independently.
2. Use a backed-up, non-production copy of the existing Flask database. Configure its connection URL through .env as DATABASE_URL; do not place credentials in source control.
3. Run python manage.py check and python manage.py test tests.test_migration_routes.
4. Exercise admin login and roles using existing staging users. Verify password reset email delivery, admin changes, blog CRUD and image upload, lead creation/status updates/CSV export, SEO updates, and redirect overrides.
5. Compare all public templates and assets against Flask at desktop, tablet, and mobile widths. Verify form delivery, Google Places cache refresh, robots, sitemap, favicon, and legacy redirects.
6. Confirm deployment static/media serving and rollback behavior before requesting a live cutover.

## Database behavior

AdminUser, Lead, BlogCategory, BlogPost, PageSeo, and LegacyRedirect map to the existing Flask table names with managed=False. The project does not create or migrate these business tables. Do not run schema changes against a live or staging database without a reviewed backup and rollback plan.

Django sessions use signed cookies, matching Flask's client-side session approach and avoiding a required django_session table. Admin users are authenticated against the existing admin_user table and existing Werkzeug password hashes.

Authentication failures and reset attempts use Django's cache for throttling. The default cache in this project is in-memory and process-local. Configure a shared cache backend before running multiple workers or hosts, and make sure the hosting proxy supplies a trustworthy client address.

## Existing Passenger configuration

The source .htaccess uses CloudLinux Passenger, mounts the application at /afripixel, and points to Python 3.11. The Django target includes its own Passenger entry point, but does not copy or edit the live .htaccess. Prepare a separate staging app root and virtual environment, then set SITE_BASE_PATH=/afripixel and SITE_URL to the scheme and host without the path prefix. Confirm static/media URLs and the hosting rewrite behavior in staging before changing any live Passenger paths.
## cPanel / Passenger

Set the application startup file to passenger_wsgi.py, configure production environment variables (SECRET_KEY, SITE_URL, ALLOWED_HOSTS, and database/email settings), install requirements/production.txt, and point static serving at STATIC_ROOT. Collect assets during deployment:

    python manage.py collectstatic --noinput

Do not set DEBUG=true in production. Production settings require a configured secret key and site URL.
