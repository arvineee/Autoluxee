"""Minimal SMTP mailer. Works with any provider (Gmail app password, Zoho, Brevo, ...)."""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app

log = logging.getLogger(__name__)


def mail_configured():
    return bool(current_app.config.get("MAIL_SERVER"))


def send_email(to_address, subject, text_body):
    """Send a plain-text email. Returns True on success, False when it could not be sent."""
    cfg = current_app.config
    if not cfg.get("MAIL_SERVER"):
        return False
    message = EmailMessage()
    message["From"] = cfg["MAIL_FROM"]
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(text_body)
    try:
        if cfg.get("MAIL_USE_SSL"):
            server = smtplib.SMTP_SSL(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=10,
                                      context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=10)
        with server:
            if cfg.get("MAIL_USE_TLS") and not cfg.get("MAIL_USE_SSL"):
                server.starttls(context=ssl.create_default_context())
            if cfg.get("MAIL_USERNAME"):
                server.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException):
        log.exception("Could not send email to %s", to_address)
        return False
