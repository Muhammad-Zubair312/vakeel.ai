"""SQLAlchemy ORM models (PostgreSQL) + async engine/session factory."""

import enum
import uuid
from datetime import datetime
from typing import AsyncGenerator, Optional

from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import (
    AsyncAttrs,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.config import get_settings


def _pg_enum(enum_cls: type, name: str) -> Enum:
    """SQLAlchemy's Enum(python_enum) binds the member *name* (e.g. "SOLO")
    by default, not `.value` ("solo") — even though these enums subclass
    `str`. Without `values_callable`, every insert/compare mismatches the
    lowercase values the Alembic migration actually created the Postgres
    enum type with. Every enum column in this file must go through this
    helper, not a bare `Enum(...)` call."""
    return Enum(enum_cls, name=name, values_callable=lambda obj: [e.value for e in obj])


class Base(AsyncAttrs, DeclarativeBase):
    pass


# --- Enums ---


class UserRole(str, enum.Enum):
    ATTORNEY = "attorney"
    PARALEGAL = "paralegal"
    ADMIN = "admin"


class SubscriptionTier(str, enum.Enum):
    SOLO = "solo"
    FIRM = "firm"
    ENTERPRISE = "enterprise"


class QueryStatus(str, enum.Enum):
    PENDING = "pending"
    PLANNING = "planning"
    RETRIEVING = "retrieving"
    VALIDATING = "validating"
    COMPLETED = "completed"
    FAILED = "failed"


# --- Models ---


class Firm(Base):
    __tablename__ = "firms"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    subscription_tier: Mapped[SubscriptionTier] = mapped_column(
        _pg_enum(SubscriptionTier, "subscription_tier"),
        nullable=False,
        default=SubscriptionTier.SOLO,
    )
    stripe_customer_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    queries_this_month: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    users: Mapped[list["User"]] = relationship(back_populates="firm", cascade="all, delete-orphan")
    research_queries: Mapped[list["ResearchQuery"]] = relationship(
        back_populates="firm", cascade="all, delete-orphan"
    )
    saved_citations: Mapped[list["SavedCitation"]] = relationship(
        back_populates="firm", cascade="all, delete-orphan"
    )
    invite_tokens: Mapped[list["InviteToken"]] = relationship(
        back_populates="firm", cascade="all, delete-orphan"
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        _pg_enum(UserRole, "user_role"), nullable=False, default=UserRole.ATTORNEY
    )
    firm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("firms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    firm: Mapped["Firm"] = relationship(back_populates="users")
    research_queries: Mapped[list["ResearchQuery"]] = relationship(back_populates="user")
    saved_citations: Mapped[list["SavedCitation"]] = relationship(back_populates="user")


class ResearchQuery(Base):
    __tablename__ = "research_queries"
    __table_args__ = (
        # Covers "this firm's queries, newest first" (history, once built —
        # see app/api/history.py) and supersedes what would otherwise be a
        # redundant standalone index on firm_id alone (leftmost-prefix rule:
        # a lookup that only filters on firm_id already uses this index).
        Index("ix_research_queries_firm_id_created_at", "firm_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    firm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("firms.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    visa_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[QueryStatus] = mapped_column(
        _pg_enum(QueryStatus, "query_status"), nullable=False, default=QueryStatus.PENDING, index=True
    )
    result_json: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    firm: Mapped["Firm"] = relationship(back_populates="research_queries")
    user: Mapped["User"] = relationship(back_populates="research_queries")


class SavedCitation(Base):
    __tablename__ = "saved_citations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    firm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("firms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_name: Mapped[str] = mapped_column(String(512), nullable=False)
    citation_string: Mapped[str] = mapped_column(String(512), nullable=False)
    court: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[Optional[list[str]]] = mapped_column(ARRAY(String), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    firm: Mapped["Firm"] = relationship(back_populates="saved_citations")
    user: Mapped["User"] = relationship(back_populates="saved_citations")


class InviteToken(Base):
    __tablename__ = "invite_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    firm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("firms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        _pg_enum(UserRole, "user_role"), nullable=False, default=UserRole.ATTORNEY
    )
    token: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    firm: Mapped["Firm"] = relationship(back_populates="invite_tokens")


# --- Engine / session factory ---
# Alembic migrations use a sync driver (psycopg2); the app uses asyncpg at runtime.

_settings = get_settings()

engine = create_async_engine(
    _settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=_settings.DB_POOL_SIZE,
    max_overflow=_settings.DB_MAX_OVERFLOW,
    pool_timeout=_settings.DB_POOL_TIMEOUT_SECONDS,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine, expire_on_commit=False, class_=AsyncSession
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency — yields a request-scoped async DB session."""
    async with AsyncSessionLocal() as session:
        yield session
