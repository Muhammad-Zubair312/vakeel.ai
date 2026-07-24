"""Auth endpoints: signup, login, refresh, logout, forgot/reset password, me.

Refresh and password-reset tokens are opaque random strings stored in Redis
(`refresh_token:{token} -> user_id`, `reset_token:{token} -> user_id`) with a
TTL, rather than a dedicated DB table — avoids a schema migration for this
section and Redis is already the right tool for short-lived, high-churn
tokens. Refresh tokens are single-use (rotated on every /refresh call).

Email delivery isn't wired up (no SMTP/SES config in Settings) — signup and
forgot-password log what would be sent instead of pretending to send it.
"""

import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.dependencies import get_current_firm, get_current_user, get_redis_client, oauth2_scheme
from app.models.database import Firm, SubscriptionTier, User, UserRole, get_db
from app.models.request import (
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SignupRequest,
)
from app.models.response import (
    AuthResponse,
    FirmResponse,
    MeResponse,
    MessageResponse,
    TokenResponse,
    UserResponse,
)

logger = logging.getLogger("vakeel.api.auth")

router = APIRouter(prefix="/auth", tags=["auth"])

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_REFRESH_KEY_PREFIX = "refresh_token"
_RESET_KEY_PREFIX = "reset_token"
_RESET_TOKEN_TTL_SECONDS = 60 * 60  # 1 hour
_REVOKED_ACCESS_KEY_PREFIX = "revoked_access"


def _hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def _verify_password(password: str, hashed: str) -> bool:
    return _pwd_context.verify(password, hashed)


def _create_access_token(user: User, settings: Settings) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    # jti gives logout something small and fixed-size to blacklist (see
    # revoke_access_token below) instead of needing the full token string.
    payload = {
        "sub": str(user.id),
        "firm_id": str(user.firm_id),
        "role": user.role.value,
        "exp": expire,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


async def revoke_access_token(token: str, redis_client: Any, settings: Settings) -> None:
    """Blacklist an access token's jti until its natural expiry.

    Best-effort: a missing/expired/malformed token has nothing worth
    revoking, so this silently no-ops rather than failing the caller (logout
    must succeed even if the caller's access token was already invalid).
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return

    jti = payload.get("jti")
    exp = payload.get("exp")
    if not jti or not exp:
        return

    ttl = int(exp - datetime.now(timezone.utc).timestamp())
    if ttl > 0:
        await redis_client.set(f"{_REVOKED_ACCESS_KEY_PREFIX}:{jti}", "1", ex=ttl)


async def _create_refresh_token(user: User, redis_client: Any, settings: Settings) -> str:
    token = secrets.token_urlsafe(48)
    ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    await redis_client.set(f"{_REFRESH_KEY_PREFIX}:{token}", str(user.id), ex=ttl)
    return token


async def _issue_tokens(user: User, redis_client: Any, settings: Settings) -> TokenResponse:
    return TokenResponse(
        access_token=_create_access_token(user, settings),
        refresh_token=await _create_refresh_token(user, redis_client, settings),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


async def _issue_auth_response(
    user: User, firm: Firm, redis_client: Any, settings: Settings
) -> AuthResponse:
    tokens = await _issue_tokens(user, redis_client, settings)
    return AuthResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=tokens.expires_in,
        id=str(user.id),
        email=user.email,
        name=user.name,
        firm_id=str(user.firm_id),
        firm_name=firm.name,
        role=user.role.value,
        subscription_tier=firm.subscription_tier.value,
    )


async def _lookup_user_by_redis_id(db: AsyncSession, raw_id: Any) -> "User | None":
    try:
        user_uuid = uuid.UUID(raw_id)
    except (ValueError, TypeError):
        return None
    result = await db.execute(select(User).where(User.id == user_uuid))
    return result.scalar_one_or_none()


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    redis_client: Any = Depends(get_redis_client),
) -> AuthResponse:
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists"
        )

    firm = Firm(name=payload.firm_name, subscription_tier=payload.subscription_tier)
    db.add(firm)
    await db.flush()  # assigns firm.id before the user row references it

    user = User(
        email=payload.email,
        hashed_password=_hash_password(payload.password),
        name=payload.name,
        role=UserRole.ATTORNEY,
        firm_id=firm.id,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    logger.info("auth.verification_email_stub", extra={"email": user.email})

    return await _issue_auth_response(user, firm, redis_client, settings)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    redis_client: Any = Depends(get_redis_client),
) -> AuthResponse:
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active or not _verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    firm_result = await db.execute(select(Firm).where(Firm.id == user.firm_id))
    firm = firm_result.scalar_one()

    return await _issue_auth_response(user, firm, redis_client, settings)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    redis_client: Any = Depends(get_redis_client),
) -> TokenResponse:
    key = f"{_REFRESH_KEY_PREFIX}:{payload.refresh_token}"
    raw_user_id = await redis_client.get(key)
    if raw_user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    await redis_client.delete(key)  # single-use — rotate on every refresh

    user = await _lookup_user_by_redis_id(db, raw_user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    return await _issue_tokens(user, redis_client, settings)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    payload: LogoutRequest,
    access_token: str | None = Depends(oauth2_scheme),
    settings: Settings = Depends(get_settings),
    redis_client: Any = Depends(get_redis_client),
) -> MessageResponse:
    await redis_client.delete(f"{_REFRESH_KEY_PREFIX}:{payload.refresh_token}")
    if access_token:
        await revoke_access_token(access_token, redis_client, settings)
    return MessageResponse(message="Logged out")


@router.post("/forgot", response_model=MessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
    redis_client: Any = Depends(get_redis_client),
) -> MessageResponse:
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    # Always return the same message whether or not the email is registered
    # — this endpoint must not be usable to enumerate accounts.
    if user is not None:
        token = secrets.token_urlsafe(32)
        await redis_client.set(f"{_RESET_KEY_PREFIX}:{token}", str(user.id), ex=_RESET_TOKEN_TTL_SECONDS)
        logger.info("auth.reset_email_stub", extra={"email": user.email})

    return MessageResponse(message="If an account with that email exists, a reset link has been sent.")


@router.post("/reset", response_model=MessageResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
    redis_client: Any = Depends(get_redis_client),
) -> MessageResponse:
    key = f"{_RESET_KEY_PREFIX}:{payload.token}"
    raw_user_id = await redis_client.get(key)
    if raw_user_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")

    user = await _lookup_user_by_redis_id(db, raw_user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")

    user.hashed_password = _hash_password(payload.new_password)
    await db.commit()
    await redis_client.delete(key)

    return MessageResponse(message="Password has been reset")


@router.get("/me", response_model=MeResponse)
async def me(
    current_user: User = Depends(get_current_user), firm: Firm = Depends(get_current_firm)
) -> MeResponse:
    return MeResponse(
        user=UserResponse(
            id=str(current_user.id),
            email=current_user.email,
            name=current_user.name,
            role=current_user.role.value,
            firm_id=str(current_user.firm_id),
            is_active=current_user.is_active,
        ),
        firm=FirmResponse(
            id=str(firm.id),
            name=firm.name,
            subscription_tier=firm.subscription_tier.value,
            queries_this_month=firm.queries_this_month,
        ),
    )
