import asyncio
import hashlib
import hmac
import secrets
import smtplib
from email.message import EmailMessage
from urllib import parse, request

from fastapi import HTTPException

from src.config import get_settings


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str) -> str:
    secret = get_settings().secret_key.encode()
    return hmac.new(secret, code.encode(), hashlib.sha256).hexdigest()


def verify_otp(code: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(code), expected_hash)


def normalize_phone(phone: str) -> str:
    value = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
    if value.startswith("0"):
        value = "+84" + value[1:]
    elif value.startswith("84"):
        value = "+" + value
    if not value.startswith("+") or not value[1:].isdigit() or not 10 <= len(value) <= 16:
        raise HTTPException(status_code=422, detail="Số điện thoại không hợp lệ")
    return value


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


def _send_twilio_sync(destination: str, code: str) -> None:
    settings = get_settings()
    if not all((settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_from_phone)):
        raise RuntimeError("Twilio Messaging chưa được cấu hình")
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
    data = parse.urlencode({
        "To": destination,
        "From": settings.twilio_from_phone,
        "Body": f"Ma OTP FinMate cua ban la {code}. Ma co hieu luc trong {settings.otp_expire_minutes} phut.",
    }).encode()
    req = request.Request(url, data=data, method="POST")
    credentials = f"{settings.twilio_account_sid}:{settings.twilio_auth_token}".encode()
    req.add_header("Authorization", "Basic " + __import__("base64").b64encode(credentials).decode())
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with request.urlopen(req, timeout=15):
        pass


async def deliver_otp(channel: str, destination: str, code: str) -> None:
    settings = get_settings()
    if settings.app_env != "production" and settings.otp_debug:
        return
    try:
        if channel == "email":
            await asyncio.to_thread(_send_email_sync, destination, code)
        else:
            await asyncio.to_thread(_send_twilio_sync, destination, code)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Không thể gửi OTP. Vui lòng thử lại sau.") from exc
