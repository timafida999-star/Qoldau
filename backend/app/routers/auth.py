import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.security import (
    create_access_token,
    create_email_verification_token,
    decode_email_verification_token,
    hash_password,
    verify_password,
)
from app.database.session import get_db
from app.models.user import User
from app.rate_limit import limiter
from app.schemas.auth import EmailVerificationRequest, LoginRequest, TokenResponse
from app.schemas.user import UserCreate, UserMe
from app.utils import email as email_utils

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def register(request: Request, payload: UserCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone or None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    _queue_verification_email(background_tasks, user)
    token = create_access_token(subject=str(user.id))
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(subject=str(user.id))
    return TokenResponse(access_token=token)


@router.post("/logout")
def logout():
    # JWT is stateless; client discards the token. Endpoint kept for API completeness.
    return {"detail": "Logged out"}


@router.get("/me", response_model=UserMe)
def read_me(current_user: User = Depends(get_current_user)):
    return current_user


def _queue_verification_email(background_tasks: BackgroundTasks, user: User) -> None:
    token = create_email_verification_token(str(user.id), user.email)
    background_tasks.add_task(email_utils.send_verification_email, user.email, user.full_name, token)


@router.post("/verify-email")
@limiter.limit("20/minute")
def verify_email(request: Request, payload: EmailVerificationRequest, db: Session = Depends(get_db)):
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="Verification link is invalid or has expired"
    )
    decoded = decode_email_verification_token(payload.token)
    if decoded is None:
        raise invalid
    raw_user_id, email = decoded
    try:
        user_id = uuid.UUID(raw_user_id)
    except ValueError:
        raise invalid

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.email != email:
        raise invalid
    if not user.email_verified:
        user.email_verified = True
        db.commit()
    return {"detail": "Email verified"}


@router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("5/hour")
def resend_verification(
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
):
    if current_user.email_verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is already verified")
    _queue_verification_email(background_tasks, current_user)
    return {"detail": "Verification email sent"}
