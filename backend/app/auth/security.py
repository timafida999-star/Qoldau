import hashlib
from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext

from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload.get("sub")
    except jwt.JWTError:
        return None


EMAIL_VERIFICATION_PURPOSE = "verify_email"


def _email_verification_key() -> str:
    # Derived from, but different to, the access-token key: a verification link
    # can never be replayed as a bearer token, and an access token can never
    # verify an email.
    return hashlib.sha256(f"{settings.jwt_secret_key}:{EMAIL_VERIFICATION_PURPOSE}".encode()).hexdigest()


def create_email_verification_token(user_id: str, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.email_verification_ttl_hours)
    payload = {"sub": user_id, "email": email, "purpose": EMAIL_VERIFICATION_PURPOSE, "exp": expire}
    return jwt.encode(payload, _email_verification_key(), algorithm=settings.jwt_algorithm)


def decode_email_verification_token(token: str) -> tuple[str, str] | None:
    """Return (user_id, email) for a valid, unexpired token, otherwise None."""
    try:
        payload = jwt.decode(token, _email_verification_key(), algorithms=[settings.jwt_algorithm])
    except jwt.JWTError:
        return None
    if payload.get("purpose") != EMAIL_VERIFICATION_PURPOSE:
        return None
    user_id, email = payload.get("sub"), payload.get("email")
    if not user_id or not email:
        return None
    return user_id, email
