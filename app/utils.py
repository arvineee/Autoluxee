"""Helpers shared by blueprints, the CLI and templates."""
import re
import uuid
from datetime import datetime, timedelta, timezone

from flask import request
from flask_login import current_user

from app.extensions import db
from app.models import AdminAuditLog


def utcnow_naive():
    """Current UTC time without tzinfo (matches how SQLite returns stored datetimes)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def make_slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:170] or uuid.uuid4().hex[:12]


def unique_slug(model, value, current_id=None):
    base = make_slug(value)
    candidate, suffix = base, 2
    while True:
        query = model.query.filter_by(slug=candidate)
        if current_id:
            query = query.filter(model.id != current_id)
        if not query.first():
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def audit(action, details="", user=None):
    """Queue an audit-log row (the caller commits). `user` overrides the signed-in user."""
    actor = user if user is not None else (current_user if current_user.is_authenticated else None)
    db.session.add(AdminAuditLog(
        user_id=actor.id if actor is not None else None,
        action=action[:120], details=details[:500],
        ip_address=(request.remote_addr or "")[:45],
    ))


def to_local(value, offset_hours=3):
    """Convert a naive-UTC datetime to local (Nairobi) time for display."""
    if value is None:
        return None
    return value + timedelta(hours=offset_hours)


def whatsapp_number(phone):
    """Normalise a Kenyan phone number to the digits-only form wa.me expects."""
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0") and len(digits) == 10:
        digits = "254" + digits[1:]
    elif len(digits) == 9 and digits[0] in "17":
        digits = "254" + digits
    return digits
