"""Small, dependency-light security helpers shared by the auth and admin blueprints."""
import hashlib
from urllib.parse import urlparse

from itsdangerous import BadData, URLSafeTimedSerializer

RESET_SALT = "autoluxe-password-reset"


def is_safe_redirect(target):
    """Allow only same-site relative paths such as /admin/products (no open redirects)."""
    if not target or not isinstance(target, str):
        return False
    if target.startswith("//") or "\\" in target:
        return False
    parts = urlparse(target)
    return not parts.scheme and not parts.netloc and target.startswith("/")


def _fingerprint(password_hash):
    return hashlib.sha256((password_hash or "").encode()).hexdigest()[:20]


def make_reset_token(secret_key, user_id, password_hash):
    """Signed token that stops working once the password changes (single use)."""
    serializer = URLSafeTimedSerializer(secret_key, salt=RESET_SALT)
    return serializer.dumps({"uid": user_id, "fp": _fingerprint(password_hash)})


def read_reset_token(secret_key, token, max_age):
    """Return (user_id, fingerprint) or None when the token is invalid or expired."""
    serializer = URLSafeTimedSerializer(secret_key, salt=RESET_SALT)
    try:
        data = serializer.loads(token, max_age=max_age)
        return int(data["uid"]), str(data["fp"])
    except (BadData, KeyError, TypeError, ValueError):
        return None


def fingerprint_matches(password_hash, fingerprint):
    return _fingerprint(password_hash) == fingerprint


def password_problem(password, confirm=None):
    """Return a human-readable problem with a new password, or None when it is fine."""
    if not isinstance(password, str) or len(password) < 8:
        return "Use at least 8 characters."
    if len(password) > 256:
        return "Use 256 characters or fewer."
    if confirm is not None and password != confirm:
        return "The two passwords do not match."
    if password.lower() in {"password1234", "123456789012", "administrator", "autoluxe12345"}:
        return "That password is too easy to guess."
    return None
