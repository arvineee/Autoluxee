"""Shared sign-in flow.

One login page serves everyone. Today only administrators may sign in; flipping
CUSTOMER_ACCOUNTS_ENABLED lets other roles (e.g. "customer") use the same page,
remember-me and password-reset flow when the shop becomes an e-commerce site.
"""
from flask import (current_app, flash, redirect, render_template, request,
                   session, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, limiter
from app.mailer import mail_configured, send_email
from app.models import Role, SiteSetting, User
from app.security import (fingerprint_matches, is_safe_redirect, make_reset_token,
                          password_problem, read_reset_token)
from app.utils import audit
from . import auth_bp

# Compared against when the email is unknown so response time does not reveal accounts.
_DUMMY_HASH = generate_password_hash("autoluxe-dummy-password")


@auth_bp.after_request
def _no_store(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _may_sign_in(user):
    """Administrators always; other roles only once customer accounts are switched on."""
    return user.is_admin or (user.is_customer and current_app.config.get("CUSTOMER_ACCOUNTS_ENABLED", False) and user.is_active)


def _landing_page(user, target):
    if is_safe_redirect(target) and (user.is_admin or not target.startswith("/admin")):
        return target
    return url_for("admin.dashboard") if user.is_admin else url_for("public.home")


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("8 per minute;40 per hour", methods=["POST"])
def login():
    target = request.values.get("next", "")
    if current_user.is_authenticated:
        return redirect(_landing_page(current_user, target))

    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()[:254]
        password = request.form.get("password", "")[:256]
        remember = request.form.get("remember") == "on"
        user = User.query.filter_by(email=email, is_active=True).first() if email else None
        valid = check_password_hash(user.password_hash if user else _DUMMY_HASH, password)
        if user and valid and _may_sign_in(user):
            login_user(user, remember=remember, fresh=True)
            # A permanent session also keeps "strong" session protection from signing
            # people out when their mobile IP address changes.
            session.permanent = remember
            audit("auth.login", "Signed in" + (" (remembered)" if remember else ""), user=user)
            db.session.commit()
            return redirect(_landing_page(user, target))
        audit("auth.login_failed", f"Failed sign-in for {email or '(blank)'}")
        db.session.commit()
        flash("That email and password don't match. Check them and try again.", "error")
    return render_template("auth/login.html", email=email, next_url=target)


@auth_bp.post("/logout")
@login_required
def logout():
    audit("auth.logout", "Signed out")
    db.session.commit()
    logout_user()
    session.permanent = False
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))


def _reset_link(token):
    path = url_for("auth.reset_password", token=token)
    base = current_app.config.get("PUBLIC_BASE_URL", "").rstrip("/")
    # Prefer a configured base URL: a forged Host header must never end up in an email.
    return f"{base}{path}" if base else request.host_url.rstrip("/") + path


def _send_reset_email(user):
    token = make_reset_token(current_app.config["SECRET_KEY"], user.id, user.password_hash)
    link = _reset_link(token)
    minutes = current_app.config["PASSWORD_RESET_MAX_AGE"] // 60
    body = (
        f"Hello,\n\nSomeone asked to reset the password for {user.email} on "
        f"{current_app.config['BUSINESS_NAME']}.\n\n"
        f"Choose a new password here (the link works once and expires in {minutes} minutes):\n{link}\n\n"
        "If you did not ask for this, ignore this email. Your password has not changed.\n"
    )
    sent = mail_configured() and send_email(user.email, "Reset your AutoLuxe password", body)
    if not sent:
        # Never put password-reset tokens or full reset URLs in logs.
        current_app.logger.warning("Password reset email could not be delivered for an account.")
    return sent


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()[:254]
        user = User.query.filter_by(email=email, is_active=True).first() if email else None
        if user and _may_sign_in(user):
            _send_reset_email(user)
            audit("auth.reset_requested", f"Password reset requested for {user.email}", user=user)
            db.session.commit()
        # Same answer whether or not the account exists.
        return redirect(url_for("auth.forgot_password", sent=1))
    return render_template("auth/forgot_password.html", sent=bool(request.args.get("sent")),
                           email_enabled=mail_configured())


def _user_from_token(token):
    parsed = read_reset_token(current_app.config["SECRET_KEY"], token,
                              current_app.config["PASSWORD_RESET_MAX_AGE"])
    if not parsed:
        return None
    user_id, fingerprint = parsed
    user = db.session.get(User, user_id)
    if user and user.is_active and fingerprint_matches(user.password_hash, fingerprint):
        return user
    return None


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def reset_password(token):
    user = _user_from_token(token)
    if user is None:
        return render_template("auth/reset_invalid.html"), 400
    if request.method == "POST":
        password = request.form.get("password", "")
        problem = password_problem(password, request.form.get("confirm", ""))
        if problem:
            flash(problem, "error")
        else:
            user.set_password(password)
            audit("auth.password_reset", "Password changed using a reset link", user=user)
            db.session.commit()
            flash("Password updated. Sign in with your new password.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/reset_password.html", token=token)



def _registration_state():
    admin_count = User.query.join(Role).filter(Role.name == "admin").count()
    bootstrap_claimed = SiteSetting.query.filter_by(key="initial_admin_claimed").first() is not None
    setting = SiteSetting.query.filter_by(key="registration_enabled").first()
    enabled = bool(setting and setting.value == "true")
    first_admin_allowed = admin_count == 0 and not bootstrap_claimed
    return first_admin_allowed or (admin_count > 0 and enabled), first_admin_allowed


@auth_bp.app_context_processor
def registration_context():
    try:
        available, _first_admin = _registration_state()
        return {"registration_available": available}
    except Exception:
        # Keep public pages available if the database is temporarily unavailable.
        db.session.rollback()
        return {"registration_available": False}


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("3 per hour", methods=["POST"])
def register():
    available, first_admin = _registration_state()
    if not available:
        return render_template("errors/404.html"), 404

    if current_user.is_authenticated:
        return redirect(_landing_page(current_user, ""))

    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()[:254]
        password = request.form.get("password", "")
        problem = password_problem(password, request.form.get("confirm", ""))

        if not email or "@" not in email or len(email) > 254:
            flash("Enter a valid email address.", "error")
        elif problem:
            flash(problem, "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists. Please sign in.", "error")
        else:
            # Re-check eligibility immediately before creating the account.
            available, first_admin = _registration_state()
            if not available:
                return render_template("errors/404.html"), 404

            try:
                if first_admin:
                    # The unique key makes the one-time bootstrap claim single-use.
                    db.session.add(SiteSetting(key="initial_admin_claimed", value="true"))
                    role_name = "admin"
                else:
                    role_name = "customer"

                role = Role.query.filter_by(name=role_name).first()
                if role is None:
                    role = Role(name=role_name)
                    db.session.add(role)
                    db.session.flush()

                user = User(email=email, role=role, is_active=True)
                user.set_password(password)
                db.session.add(user)
                db.session.flush()
                audit("admin.bootstrap" if first_admin else "customer.register",
                      "Initial administrator registered" if first_admin else "Customer account registered",
                      user=user)
                db.session.commit()
                login_user(user, fresh=True)
                session.permanent = False
                flash("Your administrator account is ready." if first_admin
                      else "Your account has been created.", "success")
                return redirect(url_for("admin.dashboard") if first_admin else url_for("public.home"))
            except Exception:
                db.session.rollback()
                current_app.logger.exception("Registration could not be completed.")
                flash("Registration could not be completed. Please try again.", "error")

    return render_template("auth/register.html", email=email, first_admin=first_admin)
