import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'autoluxe.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Phone photos are often 3-6 MB each; images are re-encoded to WEBP on upload.
    MAX_CONTENT_LENGTH = 25 * 1024 * 1024
    UPLOAD_FOLDER = str(BASE_DIR / "app" / "static" / "uploads")
    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "1") == "1"
    # Flask 3.1 validates the Host header when this allow-list is configured.
    TRUSTED_HOSTS = [host.strip() for host in os.environ.get("TRUSTED_HOSTS", "").split(",")
                     if host.strip()] or None
    # "Remember me" keeps an administrator signed in for this long.
    REMEMBER_COOKIE_DURATION = timedelta(days=30)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
    WTF_CSRF_TIME_LIMIT = 3600
    # Keep CSRF token validation; skip the HTTPS Referer check for proxy/browser compatibility.
    WTF_CSRF_SSL_STRICT = False

    # Public address used in emailed links, e.g. https://autoluxe.co.ke (recommended in production).
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")

    # Password reset links expire after this many seconds (default: 1 hour).
    PASSWORD_RESET_MAX_AGE = 3600

    # Outgoing email (used for password reset). Leave MAIL_SERVER empty to disable
    # email; reset links are then written to the application log instead.
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "1") == "1"
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "0") == "1"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_FROM = os.environ.get("MAIL_FROM", "AutoLuxe Interiors <no-reply@autoluxe.co.ke>")

    # Customer accounts may sign in; public registration is separately controlled
    # by the database-backed setting managed from Admin > Team access.
    CUSTOMER_ACCOUNTS_ENABLED = True

    # Kenya has no daylight saving, so a fixed offset is enough for display.
    DISPLAY_UTC_OFFSET_HOURS = 3
    RATELIMIT_DEFAULT = "200 per day;50 per hour"
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    BUSINESS_NAME = "AutoLuxe Interiors"
    BUSINESS_DOMAIN = "autoluxe.co.ke"
    BUSINESS_CURRENCY = "KES"
    WHATSAPP_NUMBER = "25481130536"
    SHOW_PRODUCT_PRICES = True
    ALLOW_PRODUCT_ENQUIRIES = True
