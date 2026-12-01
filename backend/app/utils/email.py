import html
import logging
import smtplib
import ssl
import sys
from email.message import EmailMessage
from typing import Optional
from urllib.parse import quote

from app.config import settings

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 15


def send_email(to: str, subject: str, text: str, html_body: Optional[str] = None) -> None:
    """Send one message, or log it when SMTP is not configured.

    Runs in a background task after the response is sent, so a mail server
    problem is logged and never fails the request that triggered it.
    """
    if not settings.smtp_host:
        logger.warning("SMTP is not configured; email to %s was not sent.\nSubject: %s\n\n%s", to, subject, text)
        return

    try:
        deliver(build_message(to, subject, text, html_body))
    except (OSError, smtplib.SMTPException):
        logger.exception("Failed to send email to %s", to)


def build_message(to: str, subject: str, text: str, html_body: Optional[str] = None) -> EmailMessage:
    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.smtp_username
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    if html_body:
        message.add_alternative(html_body, subtype="html")
    return message


def open_smtp() -> smtplib.SMTP:
    context = ssl.create_default_context()
    if settings.smtp_port == 465:
        server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS, context=context)
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS)
        server.starttls(context=context)
    try:
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
    except smtplib.SMTPException:
        server.close()
        raise
    return server


def deliver(message: EmailMessage) -> None:
    with open_smtp() as server:
        server.send_message(message)


def check_smtp(send_to: Optional[str] = None) -> str:
    """Log in to the SMTP server and optionally send a test message; raises on failure."""
    if not settings.smtp_host:
        raise RuntimeError("SMTP_HOST is not set")
    if send_to:
        deliver(build_message(send_to, "Qoldau: SMTP test", "SMTP settings work."))
        return f"Test email sent to {send_to} via {settings.smtp_host}:{settings.smtp_port}"
    with open_smtp():
        pass
    return f"Logged in to {settings.smtp_host}:{settings.smtp_port} as {settings.smtp_username or '(no login)'}"


def verification_link(token: str) -> str:
    base = settings.public_app_url.rstrip("/")
    if not base:
        logger.warning("PUBLIC_APP_URL is not set; the verification link in the email is relative")
    return f"{base}/verify-email?token={quote(token)}"


def send_verification_email(to: str, full_name: str, token: str) -> None:
    link = verification_link(token)
    hours = settings.email_verification_ttl_hours
    subject = "Qoldau: подтвердите почту / поштаңызды растаңыз / confirm your email"

    text = (
        f"Здравствуйте, {full_name}!\n"
        f"Подтвердите адрес почты для Qoldau, открыв ссылку:\n{link}\n"
        f"Ссылка действует {hours} ч. Если вы не регистрировались в Qoldau, просто проигнорируйте это письмо.\n\n"
        f"Сәлеметсіз бе, {full_name}!\n"
        f"Qoldau үшін пошта мекенжайыңызды растау үшін сілтемені ашыңыз:\n{link}\n"
        f"Сілтеме {hours} сағат жарамды. Егер Qoldau-да тіркелмеген болсаңыз, бұл хатты елемеңіз.\n\n"
        f"Hello, {full_name}!\n"
        f"Confirm your email address for Qoldau by opening this link:\n{link}\n"
        f"The link is valid for {hours} hours. If you did not sign up for Qoldau, just ignore this email.\n"
    )

    name = html.escape(full_name)
    href = html.escape(link, quote=True)
    button = (
        f'<p><a href="{href}" style="display:inline-block;padding:12px 20px;border-radius:999px;'
        'background:#2f9e6b;color:#ffffff;text-decoration:none;font-weight:600">'
        "Подтвердить почту / Поштаны растау / Confirm email</a></p>"
    )
    html_body = (
        '<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#1f2937">'
        f"<p>Здравствуйте, {name}! Подтвердите адрес почты для Qoldau.</p>"
        f"<p>Сәлеметсіз бе, {name}! Qoldau үшін пошта мекенжайыңызды растаңыз.</p>"
        f"<p>Hello, {name}! Confirm your email address for Qoldau.</p>"
        f"{button}"
        f'<p style="color:#6b7280;font-size:13px">{href}</p>'
        f'<p style="color:#6b7280;font-size:13px">{hours} ч / сағат / hours</p>'
        "</div>"
    )
    send_email(to, subject, text, html_body)


if __name__ == "__main__":
    try:
        print(check_smtp(sys.argv[1] if len(sys.argv) > 1 else None))
    except (OSError, RuntimeError, smtplib.SMTPException) as error:
        print(f"SMTP check failed: {error}", file=sys.stderr)
        sys.exit(1)
