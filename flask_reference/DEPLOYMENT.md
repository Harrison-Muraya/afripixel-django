# AfriPixel — go-live checklist

## 1. Environment (`.env`)

Copy `.env.example` to `.env` on the server and set:

| Variable | Example | Purpose |
|----------|---------|---------|
| `FLASK_ENV` | `production` | Production mode |
| `SECRET_KEY` | long random string | Session security |
| `SITE_URL` | `https://afripixelsolutions.com` | Sitemap, canonical URLs, robots.txt |
| `SITE_BASE_PATH` | empty or `/afripixel` | **URL path** visitors see — not the folder name on disk |
| `ADMIN_PASSWORD` | strong password | Admin login |
| `DB_NAME` | `afripixe_afripixel` | MySQL database name (cPanel) |
| `DB_USER` | `afripixe_dbuser` | MySQL username |
| `DB_PASSWORD` | (secret) | MySQL password |
| `DB_HOST` | `localhost` | MySQL host (optional) |

### A) Your usual setup — files in `~/afripixel`, site at **domain root**

Visitors use `https://afripixelsolutions.com/` (no `/afripixel` in the URL).

```env
SITE_URL=https://afripixelsolutions.com
SITE_BASE_PATH=
```

cPanel **Setup Python App**:

- **Application root:** `/home3/afripixe/afripixel` (where `app.py` lives — can be a “subfolder” on the account)
- **Application URL:** `/` (root — **not** `/afripixel`)

In `.htaccess` inside that app folder, use **root** Passenger settings (not `/afripixel`):

```apache
PassengerAppRoot "/home3/afripixe/afripixel"
PassengerBaseURI "/"
PassengerPython "/home3/afripixe/virtualenv/afripixel/3.11/bin/python"

RewriteEngine On
RewriteBase /
RewriteRule ^ - [L]
```

`SITE_BASE_PATH` must stay **empty**. If you set `SITE_BASE_PATH=/afripixel` while the public URL has no subfolder, you will get **404s** and broken CSS links.

### B) Site URL includes `/afripixel`

Visitors use `https://afripixelsolutions.com/afripixel/`.

```env
SITE_URL=https://afripixelsolutions.com
SITE_BASE_PATH=/afripixel
```

Keep `PassengerBaseURI "/afripixel"` and `RewriteBase /afripixel/` in `.htaccess` (as in the repo default).

## 2. MySQL (optional — switch from SQLite)

You can use MySQL in production anytime. Dependencies: `PyMySQL`, `SQLAlchemy`, `Flask-SQLAlchemy` (see `requirements.txt`).

### cPanel setup

1. **MySQL Databases** → create **database**, **user**, and add user to database with **ALL PRIVILEGES**.
2. Copy the **full** names cPanel shows (usually prefixed, e.g. `afripixe_afripixel`).
3. In `.env`:

```env
DB_NAME=afripixe_afripixel
DB_USER=afripixe_dbuser
DB_PASSWORD=your_mysql_password
DB_HOST=localhost
```

Special characters in the password are fine — the app URL-encodes them automatically.

Optional: use one line instead: `DATABASE_URL=mysql+pymysql://...` (overrides `DB_*`).

If `DB_NAME` / `DB_USER` are not set, the app falls back to SQLite (`afripixel.db`).

4. Restart the Python app (empty tables are created on first request).

### Move existing SQLite data

On your machine or server (venv active, `.env` pointing at MySQL):

```bash
pip install -r requirements.txt
# DB_NAME, DB_USER, DB_PASSWORD must be set in .env
# Optional: SQLITE_SOURCE_URL=sqlite:///afripixel.db
python scripts/migrate_sqlite_to_mysql.py --dry-run
python scripts/migrate_sqlite_to_mysql.py
```

Use `--force` only if you need to wipe the MySQL tables and re-import.

After migration: restart Passenger, log in at `/admin` and confirm blog, leads, and SEO data.

### Fresh MySQL (no SQLite file)

Skip the migration script. Set `DB_NAME`, `DB_USER`, `DB_PASSWORD`, deploy, restart — tables and the env superadmin are created automatically.

---

## 3. Local development (Windows)

Use **Python 3.10–3.13** (production cPanel uses **3.11**). If you use **Python 3.14**, install current dependencies — older SQLAlchemy 2.0.30 breaks on 3.14.

```powershell
cd C:\Users\user\Desktop\afripixel
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

If you only have Python 3.14 installed, upgrade packages in that environment:

```powershell
pip install -r requirements.txt
python app.py
```

`TypeError: Can't replace canonical symbol for '__firstlineno__'` means SQLAlchemy is too old for your Python version — run `pip install -r requirements.txt` again.

**Every page 404 on localhost:** set `FLASK_ENV=development` in `.env` (or remove duplicate `FLASK_ENV=production`). With `SITE_URL` set, production mode enables `SERVER_NAME` and Flask only accepts that domain — use `http://127.0.0.1:5000/` not the live domain URL.

### XAMPP (local MySQL)

1. Start **Apache** and **MySQL** in XAMPP.
2. Open **phpMyAdmin** → create database `afripix_web_site` (utf8mb4).
3. In `.env`:

```env
FLASK_ENV=development
DB_NAME=afripix_web_site
DB_USER=root
DB_PASSWORD=
DB_HOST=localhost
DB_PORT=3306
```

Do **not** set `DATABASE_URL=sqlite://...` — that overrides MySQL.

4. `pip install -r requirements.txt` then `python app.py` (tables are created on first run).

Optional: copy data from SQLite: `python scripts/migrate_sqlite_to_mysql.py`

---

## 4. Upload & restart

1. Upload the project to the server (e.g. `/home3/afripixe/afripixel`).
2. Install dependencies in the virtualenv: `pip install -r requirements.txt`
3. Restart the Python app in cPanel (Passenger) or your process manager.

On first start, **SEO entries are created automatically** from `data/page_seo_defaults.json` if the database has none.

Manual seed (optional):

```bash
python scripts/seed_site.py
python scripts/seed_site.py --overwrite   # refresh titles/descriptions from JSON
```

## 5. Sitemap & robots

- **Sitemap:** `https://your-domain.com/sitemap.xml` (add `SITE_BASE_PATH` if using a subfolder)
- **robots.txt:** generated dynamically; points to your sitemap

Includes: main pages, case studies, published blog posts. Pages marked **noindex** in admin are excluded.

Submit the sitemap in [Google Search Console](https://search.google.com/search-console).

## 6. Admin users & roles

After deploy, sign in with your `.env` credentials (first run creates a **superadmin** from `ADMIN_USERNAME` / `ADMIN_PASSWORD`).

| Role | Access |
|------|--------|
| **Super admin** | Everything: users, leads, blog, SEO, redirects |
| **Blog editor** | Blog posts only |
| **Leads manager** | Leads inbox only |

- **Users:** `/admin` → **Users** (superadmin) — add staff, set role, reset passwords
- **Forgot password:** `/admin/forgot-password` (needs email on the user account)
- **Change password:** **Password** button in the admin header

Optional: get a free API key at [tiny.cloud](https://www.tiny.cloud/) and set `TINYMCE_API_KEY` in `.env` for the hosted editor. Without it, the blog uses the open-source TinyMCE build (no API key required).

## 7. Edit SEO (all pages)

1. Log in: `/admin`
2. **Page SEO** — edit title and meta description per URL path
3. **Import missing pages** — adds any new routes (e.g. case studies) not yet in the database
4. Blog posts use their own SEO fields under **Blog** when editing a post

Template fallbacks still apply if no admin entry exists (case studies from JSON, blog from post fields).

## 8. Old URL redirects

**Automatic:** `data/legacy_redirects.json` — edit this file and redeploy, or use admin.

**Admin:** `/admin` → **Redirects** — add `Old path` → `New path` (301).

Examples already configured: `/about-us` → `/about`, `/contact-us` → `/contact`, old `/services/...` → new work pages.

## 9. Post-launch checks

- [ ] Homepage and key pages load over HTTPS
- [ ] View source: `<title>` and `<meta name="description">` look correct
- [ ] `/sitemap.xml` lists all public URLs with `https://` links
- [ ] Test an old URL (e.g. `/about-us`) redirects to `/about`
- [ ] Google Search Console: verify domain, submit sitemap
- [ ] Change default admin password; set `TRACKING_DEBUG=false`

## 10. CI/CD (GitHub Actions → CloudPanel staging)

Pushes to **`dev`** run tests, then deploy to `https://staging.afripixelprojects.com`.

Pull requests and pushes to `dev` / `main` run smoke tests only (`.github/workflows/ci.yml`).

### One-time SSH setup

GitHub needs a deploy key. The **private** key stays in GitHub; the **public** key goes in CloudPanel.

1. Generate a key (on your PC):

```powershell
ssh-keygen -t ed25519 -N "" -f $env:USERPROFILE\.ssh\afripixel-staging-deploy -C "github-actions-staging"
```

2. CloudPanel → site **staging.afripixelprojects.com** → **SSH/FTP** → **SSH Keys** → paste the contents of `afripixel-staging-deploy.pub`.

3. GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|--------|--------|
| `STAGING_SSH_KEY` | Full contents of `afripixel-staging-deploy` (the **private** key, including `BEGIN` / `END` lines) |

Optional repository **variables** (defaults already match staging):

| Variable | Default |
|----------|---------|
| `STAGING_HOST` | `41.139.239.37` |
| `STAGING_USER` | `afripixelprojects-staging` |
| `STAGING_PATH` | `/home/afripixelprojects-staging/htdocs/staging.afripixelprojects.com` |
| `STAGING_PORT` | `22` |

4. Keep the server `.env` in place. Deploys **do not overwrite** `.env` or `venv/`.

5. Push to `dev` (or run **Actions → Deploy staging → Run workflow**).

After deploy, Gunicorn is restarted on `127.0.0.1:8100`. The CloudPanel site user cannot edit crontab over SSH, so reboot persistence is optional: CloudPanel → **Cron Jobs** → add

```text
@reboot /home/afripixelprojects-staging/htdocs/staging.afripixelprojects.com/deploy/start-gunicorn.sh
```

### Production

`main` is not auto-deployed yet (production is still the cPanel app). Say if you want the same pipeline pointed at production.

---

## 11. cPanel / Passenger notes

- `passenger_wsgi.py` loads `app.py`
- **`PassengerBaseURI` and `SITE_BASE_PATH` must match the public URL**, not the folder name on the server
- Repo `.htaccess` defaults to **setup B** (`/afripixel` in the URL). For **setup A** (domain root), change `.htaccess` as in section 1A
- Writable folder for SQLite: ensure `afripixel.db` and `tmp/` are writable by the web user
- After any `.env` or `.htaccess` change: **Restart** the Python app in cPanel
