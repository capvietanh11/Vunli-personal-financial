import asyncio
import hashlib
import hmac
import secrets
import smtplib
from email.message import EmailMessage

from fastapi import HTTPException

from src.config import get_settings


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str) -> str:
    secret = get_settings().secret_key.encode()
    return hmac.new(secret, code.encode(), hashlib.sha256).hexdigest()


def verify_otp(code: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(code), expected_hash)


def mask_destination(destination: str) -> str:
    if "@" in destination:
        local, domain = destination.split("@", 1)
        return f"{local[:2]}***@{domain}"
    return f"{destination[:4]}***{destination[-3:]}"


def _send_email_sync(destination: str, code: str) -> None:
    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("SMTP chưa được cấu hình")
    message = EmailMessage()
    message["Subject"] = "Mã xác minh FinMate"
    message["From"] = settings.smtp_from_email
    message["To"] = destination
    message.set_content(f"Mã OTP FinMate của bạn là {code}. Mã có hiệu lực trong {settings.otp_expire_minutes} phút.")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)


async def deliver_otp(channel: str, destination: str, code: str) -> None:
    settings = get_settings()
    if settings.app_env != "production" and settings.otp_debug:
        return
    try:
        if channel != "email":
            raise RuntimeError("Kênh OTP không được hỗ trợ")
        await asyncio.to_thread(_send_email_sync, destination, code)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Không thể gửi OTP. Vui lòng thử lại sau.") from exc
