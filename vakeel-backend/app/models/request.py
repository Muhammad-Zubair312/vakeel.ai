"""Pydantic request models for the API layer."""

from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.models.database import SubscriptionTier


class ResearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=4000)
    visa_category: Optional[str] = Field(default=None, max_length=64)
    session_id: Optional[str] = Field(
        default=None, description="Continue an existing research session's context graph, if provided."
    )


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=10, max_length=128)
    name: str = Field(..., min_length=1, max_length=255)
    firm_name: str = Field(..., min_length=1, max_length=255)
    subscription_tier: SubscriptionTier = SubscriptionTier.SOLO


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=10, max_length=128)
