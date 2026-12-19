# Security and Engineering Review

**Project:** AutoLuxe Interiors  
**Review scope:** Repository source, configuration, authentication, administration, public routes, templates, data models, migrations and existing tests.  
**Review date:** 19 December 2026  
**Status:** Ongoing hardening review. Runtime verification and production deployment verification remain outstanding.

## Executive summary

AutoLuxe is a Flask application for a premium automotive-interiors catalogue and customer enquiries. It is not currently an e-commerce application: the reviewed code has no checkout, cart or payment workflow, and the first administrator is bootstrapped through a one-time registration flow. Customer registration is disabled until an administrator enables it.

The project already has a useful modular foundation: public, authentication and administration blueprints; SQLAlchemy models; migrations; CLI commands; image processing; enquiry management; audit logging; and automated tests. The admin sign-in route is implemented at `/login`, with `/admin/login` retained as a compatibility route.

This review added baseline hardening and made the admin entry point explicit. It does not claim a complete security certification or a successful runtime test run.

## Repository architecture observed

- `app/public`: public homepage, catalogue, product details and contact/enquiry routes.
- `app/auth`: sign-in, sign-out, password reset and session handling.
- `app/admin`: catalogue, categories, team access, enquiries, account management and activity log.
- `app/models`: users/roles, products/categories/images, enquiries and admin audit records.
- `app/extensions.py`: shared Flask extensions (database, migrations, login, CSRF and rate limiting).
- `config.py`: environment-driven application configuration.
- `migrations/`: Alembic migration history.
- `tests/`: smoke, security and admin-flow tests.
- `app/static/`: frontend assets, brand assets and product uploads.

## Changes made in this review

1. **Admin entry point:** the public footer now says **Admin login** and points to `/admin/login`. That route safely redirects to the shared sign-in page at `/login`.
2. **Secure-cookie example:** `.env.example` now defaults to secure cookies. For local HTTP-only development, set `COOKIE_SECURE=0`; do not use that setting in production.
3. **Trusted host support:** added an optional comma-separated `TRUSTED_HOSTS` configuration, intended to be set to the real production hostnames.
4. **Secret validation:** production startup now rejects a missing, placeholder or short secret key. Test configurations remain supported.
5. **Baseline response headers:** responses now receive content-type sniffing protection, clickjacking protection, a conservative referrer policy and a restrictive permissions policy. HSTS is added on HTTPS requests.
6. **Rate-limit visibility:** removed the blanket exemption for the entire admin blueprint, so admin actions remain subject to the application's default limits. The app logs a warning when production uses in-memory rate-limit storage.
7. **Password-reset log safety:** reset tokens and full reset URLs are no longer written to application logs when email delivery is unavailable. Use the server-side `flask reset-admin-password` command for administrative recovery until SMTP is configured.
8. **Remember-me default:** the sign-in form no longer selects the 30-day remember-me option by default.

## Security controls already present in the reviewed source

- Global Flask-WTF CSRF protection.
- Password hashing through Werkzeug.
- Login throttling and separate throttles for password-reset actions.
- Generic sign-in and password-reset responses to reduce account discovery.
- Signed, expiring password-reset tokens tied to the current password hash.
- Same-site redirect validation for post-login navigation.
- Flask-Login session management with strong session protection.
- Admin-only route decorator and role check.
- POST-only sign-out and state-changing admin actions.
- SQLAlchemy ORM queries rather than hand-built SQL statements.
- Image uploads are decoded and re-encoded as WEBP; file extensions are allow-listed; image dimensions and per-product image counts are limited.
- Uploaded files and local instance data are excluded by `.gitignore`.
- Administrative actions are written to an audit log.
- The first administrator registration is one-time; subsequent public registrations create customer accounts only when the database-backed registration switch is enabled.

## Findings and remaining work

### High priority before public production launch

- **Rate-limit backend:** the default `memory://` store is not shared between Gunicorn workers and resets on process restart. Configure Redis (or another supported persistent shared backend) using `RATELIMIT_STORAGE_URI`.
- **Canonical origin and Host validation:** set `PUBLIC_BASE_URL=https://autoluxe.co.ke` and `TRUSTED_HOSTS=autoluxe.co.ke,www.autoluxe.co.ke` (adjust to the actual domains). This avoids generating canonical links and password-reset URLs from an untrusted request host.
- **Reverse-proxy trust:** configure Nginx/Gunicorn and forwarded headers deliberately. Trust forwarded scheme and client-IP headers only from the known local reverse proxy. Confirm HTTPS detection so HSTS is emitted in production.
- **Content Security Policy:** not enabled yet. The current templates load Tailwind from a CDN and contain inline scripts/styles. First compile frontend assets locally and remove or nonce inline code; then introduce and test a restrictive CSP. A premature policy would break the current interface.
- **Runtime test execution:** install the pinned application dependencies in a controlled environment and run the full test suite. The repository's README explicitly notes that a runtime test pass has not yet been established.
- **Database and media backups:** automate encrypted, off-host backups of the database and uploaded media. Test restoration, not only backup creation.
- **Dependency governance:** pin and regularly review dependencies; add automated dependency and secret scanning in CI. Do not commit production secrets or real customer data.

### Important security improvements

- Add multi-factor authentication for administrator accounts, preferably TOTP or passkeys, with recovery codes stored safely.
- Add session revocation/versioning so password resets and administrator security events can invalidate existing sessions.
- Review the 30-day remember-me duration and provide an administrator control to revoke remembered devices.
- Use a common-password blocklist and consider breached-password screening without transmitting plaintext passwords to third parties.
- Add an explicit retention and deletion policy for enquiries and audit records. Audit records currently include client IP addresses.
- Add granular permissions if more staff roles are introduced; the current role model is primarily admin/customer.
- Store uploaded media outside the application code tree in production, enforce storage quotas, and back up media separately.
- Add image-processing tests for invalid, oversized, malformed and unusually large image inputs.
- Validate contact email addresses with the existing email-validation dependency rather than relying only on a simple character check.
- Add pagination to the public catalogue and appropriate request limits to search endpoints as the catalogue grows.
- Add structured operational logging, monitoring, health checks and alerts for repeated authentication failures, mail delivery failures and application errors.

### Maintainability and product readiness

- The code is already split into Flask blueprints and model modules. Continue this approach by extracting repeated validation, image storage, enquiry workflows and admin permission checks into focused service modules.
- Replace the Tailwind CDN runtime with a locally built, versioned asset bundle for predictable performance and a stronger CSP.
- Add a CI workflow that runs formatting, linting, type checks where practical, migrations checks and pytest on each pull request.
- Add migration tests against both a fresh database and a copy of the current schema before production upgrades.
- Add accessibility checks for keyboard navigation, visible focus, form labels, contrast and mobile layouts.
- Confirm all business details, WhatsApp contact details, legal pages and public-facing copy before launch.

## Current product scope

The current application should remain a **catalogue and enquiry website**, not an online store. Keep the following disabled or absent for this phase:

- Public customer registration remains disabled unless an administrator enables it in Team access.
- Shopping cart and checkout.
- Payment gateways and payment collection.
- Order fulfilment and transaction workflows.

Future commerce can be introduced later as a separate module with its own threat model, data model, payment-provider verification and tests. Do not enable it merely by changing a feature flag without implementing and reviewing those workflows.

## Admin access

- Public-facing admin link: **Admin login** in the site footer.
- Compatibility URL: `/admin/login`.
- Shared sign-in URL: `/login`.
- Dashboard: `/admin/`.
- First administrator: the initial one-time registration at `/register` creates the first admin, then closes automatically. Alternatively, use the CLI command `flask --app run.py create-admin`.

Do not publish administrator credentials or put passwords in source control, issue comments or deployment logs.

## Production deployment checklist

- [ ] Set a unique random `SECRET_KEY` of at least 32 characters.
- [ ] Set `COOKIE_SECURE=1` and enforce HTTPS.
- [ ] Set the correct `PUBLIC_BASE_URL` and `TRUSTED_HOSTS`.
- [ ] Configure Redis for rate limiting.
- [ ] Configure SMTP and test password reset delivery.
- [ ] Configure Nginx, Gunicorn, firewall, TLS renewal and trusted proxy headers.
- [ ] Run database migrations after a verified backup.
- [ ] Run pytest and the upload/authentication smoke tests.
- [ ] Verify admin login, logout, password reset, team access and enquiry handling.
- [ ] Verify backups and perform a restore rehearsal.
- [ ] Enable monitoring, log rotation and dependency/security scanning.
- [ ] Review privacy, cookie and enquiry-retention notices.

## Verification limitations

This review used the source available on the repository's `master` branch. It did not execute the application on the target VPS, inspect live environment secrets, verify SMTP, run a browser accessibility audit, or perform a production penetration test. The hardening commits must be followed by a local/CI test run and deployment verification before describing the application as production-secure.
