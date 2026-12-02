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

Set the application startup file to passenger_wsgi.py. It selects config.settings.production, which loads .env.production when present (host environment variables take precedence). Configure SECRET_KEY, SITE_URL, ALLOWED_HOSTS, and database/email settings, install requirements/production.txt, and point static serving at STATIC_ROOT. The production env file is git-ignored and must remain access-restricted. Collect assets during deployment:

    python manage.py collectstatic --noinput

Do not set DEBUG=true in production. Production settings require a configured secret key and site URL.

## Reusing Flask environment variables

Django already accepts the existing names for settings that transfer directly:

| Purpose | Variables Django reads |
| --- | --- |
| Site origin and mount path | `SITE_URL`, `SITE_BASE_PATH` |
| MySQL connection | `DATABASE_URL` or `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` |
| Outbound email | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS`, `SMTP_USE_SSL`, `MAIL_FROM`, `MAIL_TO`, `MAIL_CC` |
| Analytics and ads | `GA4_ID`, `GOOGLE_ADS_ID`, `META_PIXEL_ID`, `SEARCH_CONSOLE_VERIFICATION`, `GOOGLE_ADS_LABEL_*`, `TRACKING_DEBUG` |
| Google Reviews | `GOOGLE_REVIEWS_EMBED_SRC`, `GOOGLE_BUSINESS_REVIEWS_URL`, `GOOGLE_REVIEWS_EMBED_HEIGHT`, `GOOGLE_PLACES_API_KEY`, `GOOGLE_PLACE_ID`, `GOOGLE_PLACES_REVIEWS_CACHE_SECONDS` |
| Other integrations | `DEFAULT_OG_IMAGE`, `TINYMCE_API_KEY`, `SITE_BUSINESS_NAME`, `SITE_PHONE`, `SITE_SCHEMA_DESCRIPTION` |

`FLASK_ENV`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` are Flask-only and are not used by Django. Configure Django with its own unique `SECRET_KEY` and `DJANGO_SETTINGS_MODULE=config.settings.production`; Django authenticates against the mapped `admin_user` table. Keep production credentials in the hosting environment or a protected, ignored environment file. The development `.env` remains configured for local work and should not be replaced with live database or mail credentials.
