import smtplib
from email.message import EmailMessage

from src.config import get_settings


def send_email_sync(destination: str, subject: str, body: str) -> None:
    """Blocking SMTP send — call via asyncio.to_thread from async code. Raises if SMTP
    isn't configured or the send fails; callers decide how to handle that. Shared by
    OTP delivery (src/services/otp.py) and ops alerting (src/services/alerts.py) so
    there's one place that knows how to talk to the SMTP server."""
    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("SMTP chưa được cấu hình")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email
    message["To"] = destination
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
