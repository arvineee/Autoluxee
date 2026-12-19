import os
from pathlib import Path
from flask import Flask, render_template
from dotenv import load_dotenv

from config import Config
from .extensions import db, migrate, login_manager, csrf, limiter

def create_app(config_class=Config):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    secret_key = app.config.get("SECRET_KEY")
    if not secret_key:
        raise RuntimeError("SECRET_KEY is required. Copy .env.example to .env and set a unique secret.")
    if not app.testing and (len(secret_key) < 32 or secret_key == "replace-with-a-long-random-secret"):
        raise RuntimeError("Use a unique SECRET_KEY of at least 32 characters in production.")

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True) if app.config.get("UPLOAD_FOLDER") else None

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.session_protection = "strong"
    csrf.init_app(app)
    limiter.init_app(app)
    if not app.testing and str(app.config.get("RATELIMIT_STORAGE_URI", "")).startswith("memory://"):
        app.logger.warning("Rate limits use in-memory storage; configure Redis for multi-worker production.")

    from . import models  # noqa: F401
    from .public import public_bp
    from .auth import auth_bp
    from .admin import admin_bp
    from .cli import register_commands
    from .utils import to_local, whatsapp_number, utcnow_naive

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    register_commands(app)

    # ---- root-level files: favicon, web manifest, robots.txt, sitemap.xml ----
    from flask import Response, jsonify, request, send_from_directory, url_for as _url_for
    from .models import Category, Product

    def _site_url():
        return (app.config.get("PUBLIC_BASE_URL") or request.url_root).rstrip("/")

    @app.get("/favicon.ico", endpoint="favicon")
    @limiter.exempt
    def favicon():
        response = send_from_directory(app.static_folder, "favicon.ico", mimetype="image/x-icon")
        response.headers["Cache-Control"] = "public, max-age=604800"
        return response

    @app.get("/site.webmanifest", endpoint="manifest")
    @limiter.exempt
    def manifest():
        icons = [{"src": _url_for("static", filename=f"brand/icon-{n}.png"), "sizes": f"{n}x{n}",
                  "type": "image/png"} for n in (192, 512)]
        return jsonify(name="AutoLuxe Interiors", short_name="AutoLuxe", start_url="/",
                       display="standalone", background_color="#000000", theme_color="#05080e",
                       icons=icons)

    @app.get("/robots.txt")
    @limiter.exempt
    def robots():
        body = f"User-agent: *\nDisallow: /admin/\nDisallow: /login\nDisallow: /forgot-password\nDisallow: /reset-password/\nSitemap: {_site_url()}/sitemap.xml\n"
        return Response(body, mimetype="text/plain")

    @app.get("/sitemap.xml")
    @limiter.exempt
    def sitemap():
        base = _site_url()
        urls = [(base + path, None) for path in ("/", "/catalogue", "/about", "/contact")]
        products = Product.query.join(Category).filter(
            Product.is_available.is_(True), Category.is_active.is_(True)).all()
        for product in products:
            stamp = (product.updated_at or product.created_at)
            urls.append((base + _url_for("public.product_detail", slug=product.slug),
                         stamp.strftime("%Y-%m-%d") if stamp else None))
        rows = "".join(f"<url><loc>{loc}</loc>" + (f"<lastmod>{mod}</lastmod>" if mod else "") + "</url>"
                       for loc, mod in urls)
        xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>'
        return Response(xml, mimetype="application/xml")

    @app.after_request
    def apply_security_headers(response):
        # Conservative browser protections that do not break the current CDN-based frontend.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @app.template_filter("local_dt")
    def local_dt_filter(value):
        return to_local(value, app.config.get("DISPLAY_UTC_OFFSET_HOURS", 3))

    @app.template_filter("timeago")
    def timeago_filter(value):
        if value is None:
            return ""
        seconds = int((utcnow_naive() - value).total_seconds())
        if seconds < 60:
            return "just now"
        if seconds < 3600:
            return f"{seconds // 60} min ago"
        if seconds < 86400:
            return f"{seconds // 3600} h ago"
        if seconds < 86400 * 7:
            return f"{seconds // 86400} d ago"
        return to_local(value, app.config.get("DISPLAY_UTC_OFFSET_HOURS", 3)).strftime("%d %b %Y")

    @app.template_filter("kes")
    def kes_filter(value):
        return "—" if value is None else f"KES {value:,}"

    app.add_template_filter(whatsapp_number, "wa_number")

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    def _error_page(code, title, message):
        return render_template("errors/error.html", code=code, title=title, message=message), code

    @app.errorhandler(403)
    def forbidden(_error):
        return _error_page(403, "You don't have access to this page",
                           "This area is for administrators. Sign in with an administrator account to continue.")

    @app.errorhandler(413)
    def too_large(_error):
        limit = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return _error_page(413, "That upload is too large",
                           f"Uploads are limited to {limit} MB in total. Go back and choose fewer or smaller photos.")

    @app.errorhandler(429)
    def rate_limited(_error):
        return _error_page(429, "Too many attempts",
                           "Please wait a few minutes and try again.")

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        return _error_page(500, "Something went wrong on our side",
                           "The problem has been logged. Please try again in a moment.")

    return app
