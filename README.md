# AutoLuxe Interiors

Flask foundation for the AutoLuxe Interiors catalogue and future e-commerce platform.

## Confirmed project settings

- Domain: `autoluxe.co.ke`
- Hosting: VPS
- Currency: KES
- Product pricing: display prices and allow WhatsApp enquiries
- WhatsApp: `+25481130536` (stored in international digits-only form)
- Initial administration: one administrator; role model is extensible

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Generate a secret key and place it in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Initialize the database:

```bash
flask --app run.py db init
flask --app run.py db migrate -m "Initial database"
flask --app run.py db upgrade
```

Create the first administrator:

```bash
flask --app run.py create-admin
```

Run locally:

```bash
flask --app run.py run --debug
```

## Production notes

- Use HTTPS and set `COOKIE_SECURE=1`.
- Keep `.env`, database files and uploads out of source control.
- Use a strong unique `SECRET_KEY`.
- Back up the SQLite database and uploaded media.
- Use a persistent rate-limit backend (for example Redis) in production.
- SQLite is the initial database. Move to PostgreSQL when concurrent writes,
  operational scale or deployment topology requires it.
- Do not expose Flask's development server in production; use Gunicorn behind
  Nginx or another reverse proxy.
- Configure trusted hosts, TLS, firewall rules, OS updates and log rotation
  as part of VPS deployment.

## Catalogue administration (implemented)

After creating the administrator and upgrading the database, seed the initial product categories:

```bash
flask --app run.py seed-categories
```

Sign in at `/admin/login` to manage categories and products. Product management supports
KES prices (or price-on-enquiry), visibility, availability, featured listings, search,
category filtering and a product image. Uploaded images are decoded and re-encoded as
WEBP before being stored. The public `/catalogue` page reads active categories and
available products from the database and provides WhatsApp enquiry links.

For production, move uploads to a persistent dedicated media directory and configure
backups. SQLite is suitable for the initial single-VPS deployment; use PostgreSQL before
introducing multiple application instances or sustained concurrent writes.

## Verification status

Python source files pass bytecode compilation. Runtime tests have not yet been run in
this build environment because package installation was blocked by unavailable network
access. Run `pytest` after installing `requirements.txt` on your development machine or VPS.


## Phase 3: public storefront

The public storefront now includes a responsive branded navigation, homepage sections,
database-driven category links, featured product cards, catalogue search/filtering,
product detail pages, related products, and WhatsApp enquiry links. The catalogue uses
a same-origin JSON endpoint for progressive AJAX filtering and falls back to a normal
GET form submission if the request fails.

Routes:
- `/` — homepage
- `/catalogue` — searchable catalogue
- `/catalogue/search` — JSON search endpoint
- `/product/<slug>` — product detail
- `/about` and `/contact` — information pages

Before production launch, replace the Tailwind CDN with a compiled/minified Tailwind
build, configure HTTPS and secure cookies, set a production rate-limit store, and test
uploads, backups, and database migrations on the VPS.

## Phase 4: administration and customer enquiries

The administration area now includes:
- Dashboard counts for products, categories, availability, new enquiries and active administrators.
- Multiple product image uploads (up to 8 per product), image removal, server-side decoding/re-encoding to WEBP, and a 20-megapixel image limit.
- Administrator team management. The first administrator is still created through `flask --app run.py create-admin`; additional accounts can be added from `/admin/team`.
- Protection against disabling the currently signed-in administrator or leaving the system without an active administrator.
- An administrative activity log at `/admin/activity`.
- A contact form that stores customer enquiries in the database; administrators can review and update enquiry status at `/admin/enquiries`.
- Rate limiting on login and public enquiry submissions, in addition to CSRF protection on forms.

### Updating an existing Phase 3 installation

1. Back up the SQLite database and the `app/static/uploads/` directory.
2. Install the updated requirements.
3. Generate and review the migration for the new `admin_audit_logs` and `enquiries` tables:

```bash
flask --app run.py db migrate -m "Add admin audit logs and enquiries"
flask --app run.py db upgrade
```

4. Restart Gunicorn through your VPS process manager.
5. Test `/admin/login`, `/admin/team`, `/admin/enquiries`, `/admin/activity`, product image uploads and the public contact form over HTTPS.

For a brand-new installation, use the normal initial migration procedure in Local setup instead. Never delete the existing SQLite database or migrations to apply this update.

## Phase 4 verification

Python bytecode compilation is checked during packaging. Full Flask tests still need to be run in an environment with the dependencies installed (`pip install -r requirements.txt`, then `pytest`). The build environment used for this package does not currently have Flask installed, so no runtime test pass is claimed.

## Phase 5: sign-in, editable products and demo catalogue

### Signing in
- One sign-in page at `/login` (the old `/admin/login` redirects there). **Remember me** keeps you signed in for `REMEMBER_COOKIE_DURATION`; leave it unticked on shared devices.
- **Forgot password** (`/forgot-password`) emails a signed, single-use link that expires after `PASSWORD_RESET_MAX_AGE` seconds. The page gives the same answer whether or not the email exists.
- Set `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` and `PUBLIC_BASE_URL` (see `.env.example`). Without `MAIL_SERVER` the reset link is written to the server log instead. On PythonAnywhere free accounts outbound SMTP is limited to whitelisted hosts.
- Locked out? Run `flask reset-admin-password` (it prompts for the email and a new password).
- Future e-commerce: set `CUSTOMER_ACCOUNTS_ENABLED=True` and users with a non-admin role can use the same page, remember-me and reset flow. It is `False` today, so only admins can sign in. The admin area is exempt from the public rate limits; the sign-in and reset forms keep their own.

### Editing products
Admin → Products: search, filter, sort, quick toggles (available, featured, price shown), bulk actions, duplicate, and a full editor with image upload, main-photo choice, alt text and delete. Renaming a product keeps its public URL.

### Demo catalogue
```
flask seed-demo                # 30 products across 10 categories, images, sample enquiries
flask seed-demo --no-enquiries
flask seed-demo --reset        # remove the demo data and load it again
flask remove-demo              # remove it (also a button on the dashboard)
```
Demo records are tagged, so your own products are never touched. No database migration is needed for this phase. Run `pytest` after updating.

### Logo, favicon and SEO
Brand files live in `app/static/brand/` (logo, app icons, 1200x630 share image) and `app/static/favicon.ico`. Every public page gets a canonical link, Open Graph and Twitter tags (product pages share their first photo), and the home page carries business structured data. `/robots.txt` and `/sitemap.xml` are generated automatically; admin and sign-in pages are `noindex`. Set `PUBLIC_BASE_URL=https://your-domain` in `.env` so links in tags and the sitemap use your real domain. Browsers cache favicons hard, so hard-refresh to see the new one.


## Current product scope

AutoLuxe is currently a catalogue and enquiry website. Customer registration is disabled.
There is no shopping cart, checkout, payment gateway or order-processing workflow in this phase.

- Public website: `/`
- Catalogue: `/catalogue`
- Admin entry link: **Admin login** in the public-site footer
- Admin compatibility URL: `/admin/login`
- Shared sign-in URL: `/login`
- Admin dashboard: `/admin/`

## Security review

See [SECURITY.md](SECURITY.md) for the repository review, hardening changes, remaining
security work and production deployment checklist. In particular, production deployments
must configure a strong secret, HTTPS, trusted hostnames, a shared rate-limit backend,
SMTP password resets, backups and monitoring. A source review is not a substitute for
running the test suite and verifying the deployed environment.
