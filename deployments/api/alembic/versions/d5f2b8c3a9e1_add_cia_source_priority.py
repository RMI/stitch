"""add cia source priority

Revision ID: d5f2b8c3a9e1
Revises: c7e1a4d8f2b6
Create Date: 2026-12-30 00:00:00.000000
"""

from __future__ import annotations

from alembic import op

# revision identifiers, used by Alembic.
revision = "d5f2b8c3a9e1"
down_revision = "c7e1a4d8f2b6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # cia goes just below aapg (45), so only llm, the last source, has to move.
    op.execute("UPDATE og_field_source_priority SET priority = 47 WHERE source = 'llm'")
    op.execute(
        "INSERT INTO og_field_source_priority (source, priority) VALUES ('cia', 46)"
    )


def downgrade() -> None:
    raise RuntimeError(f"Irreversible migration: {revision}")
