"""initial schema — firms, users, research_queries, saved_citations, invite_tokens

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-07-21
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # NOTE: do not also call `.create(bind, checkfirst=True)` on these
    # up front — op.create_table() below issues its own CREATE TYPE for
    # each enum column on first use (checkfirst=False internally), so a
    # separate manual create raises DuplicateObject the moment the first
    # table using it is created. Each type must be created exactly once;
    # `user_role` is reused across two tables, so its second occurrence
    # (invite_tokens) uses create_type=False to skip re-creating it.
    subscription_tier = postgresql.ENUM(
        "solo", "firm", "enterprise", name="subscription_tier"
    )
    user_role = postgresql.ENUM("attorney", "paralegal", "admin", name="user_role")
    user_role_existing = postgresql.ENUM(
        "attorney", "paralegal", "admin", name="user_role", create_type=False
    )
    query_status = postgresql.ENUM(
        "pending", "planning", "retrieving", "validating", "completed", "failed",
        name="query_status",
    )

    op.create_table(
        "firms",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "subscription_tier",
            subscription_tier,
            nullable=False,
            server_default="solo",
        ),
        sa.Column("stripe_customer_id", sa.String(length=255), nullable=True),
        sa.Column("queries_this_month", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False, server_default="attorney"),
        sa.Column("firm_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["firm_id"], ["firms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_firm_id", "users", ["firm_id"])

    op.create_table(
        "research_queries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("firm_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("visa_category", sa.String(length=64), nullable=True),
        sa.Column("status", query_status, nullable=False, server_default="pending"),
        sa.Column("result_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("cost_usd", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["firm_id"], ["firms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_queries_firm_id", "research_queries", ["firm_id"])
    op.create_index("ix_research_queries_user_id", "research_queries", ["user_id"])
    op.create_index("ix_research_queries_visa_category", "research_queries", ["visa_category"])
    op.create_index("ix_research_queries_created_at", "research_queries", ["created_at"])

    op.create_table(
        "saved_citations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("firm_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_name", sa.String(length=512), nullable=False),
        sa.Column("citation_string", sa.String(length=512), nullable=False),
        sa.Column("court", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("tags", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["firm_id"], ["firms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_saved_citations_firm_id", "saved_citations", ["firm_id"])
    op.create_index("ix_saved_citations_user_id", "saved_citations", ["user_id"])

    op.create_table(
        "invite_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("firm_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("role", user_role_existing, nullable=False, server_default="attorney"),
        sa.Column("token", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["firm_id"], ["firms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
    )
    op.create_index("ix_invite_tokens_firm_id", "invite_tokens", ["firm_id"])
    op.create_index("ix_invite_tokens_token", "invite_tokens", ["token"])


def downgrade() -> None:
    op.drop_index("ix_invite_tokens_token", table_name="invite_tokens")
    op.drop_index("ix_invite_tokens_firm_id", table_name="invite_tokens")
    op.drop_table("invite_tokens")

    op.drop_index("ix_saved_citations_user_id", table_name="saved_citations")
    op.drop_index("ix_saved_citations_firm_id", table_name="saved_citations")
    op.drop_table("saved_citations")

    op.drop_index("ix_research_queries_created_at", table_name="research_queries")
    op.drop_index("ix_research_queries_visa_category", table_name="research_queries")
    op.drop_index("ix_research_queries_user_id", table_name="research_queries")
    op.drop_index("ix_research_queries_firm_id", table_name="research_queries")
    op.drop_table("research_queries")

    op.drop_index("ix_users_firm_id", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    op.drop_table("firms")

    postgresql.ENUM(name="query_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="user_role").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="subscription_tier").drop(op.get_bind(), checkfirst=True)
