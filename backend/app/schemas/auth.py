from pydantic import BaseModel, Field

from app.schemas.fields import Email, ExistingPassword


class LoginRequest(BaseModel):
    email: Email
    password: ExistingPassword


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EmailVerificationRequest(BaseModel):
    token: str = Field(min_length=10, max_length=2000)
