"""research_queries perf indexes — composite (firm_id, created_at), status

Replaces the standalone firm_id and created_at indexes with a composite one
covering the actual access pattern ("this firm's queries, newest first" —
history, once built), and adds one on status per Section 3's performance
pass. See app/models/database.py's ResearchQuery for the matching ORM
change.

Revision ID: 0002_perf_indexes
Revises: 0001_initial_schema
Create Date: 2026-07-22
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_perf_indexes"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("ix_research_queries_firm_id", table_name="research_queries")
    op.drop_index("ix_research_queries_created_at", table_name="research_queries")
    op.create_index(
        "ix_research_queries_firm_id_created_at", "research_queries", ["firm_id", "created_at"]
    )
    op.create_index("ix_research_queries_status", "research_queries", ["status"])


def downgrade() -> None:
    op.drop_index("ix_research_queries_status", table_name="research_queries")
    op.drop_index("ix_research_queries_firm_id_created_at", table_name="research_queries")
    op.create_index("ix_research_queries_created_at", "research_queries", ["created_at"])
    op.create_index("ix_research_queries_firm_id", "research_queries", ["firm_id"])
