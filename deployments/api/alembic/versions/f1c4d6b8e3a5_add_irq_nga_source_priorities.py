"""add irq and nga source priorities

Revision ID: f1c4d6b8e3a5
Revises: e9b3c5a7d2f4
Create Date: 2026-12-23 00:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "f1c4d6b8e3a5"
down_revision = "e9b3c5a7d2f4"
branch_labels = None
depends_on = None

_REV_SOURCE_PRIORITY = (
    "rmi",
    "wm",
    "ccr",
    "bc",
    "alb",
    "nor",
    "tx",
    "la",
    "wy",
    "co",
    "nd",
    "nm",
    "ca",
    "ak",
    "pa",
    "oh",
    "ut",
    "ok",
    "wv",
    "bra",
    "irq",
    "nga",
    "gem",
    "llm",
)


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text("UPDATE og_field_source_priority SET priority = priority + 100")
    )
    existing = {
        row[0]
        for row in bind.execute(sa.text("SELECT source FROM og_field_source_priority"))
    }
    for priority, source in enumerate(_REV_SOURCE_PRIORITY, start=1):
        if source in existing:
            bind.execute(
                sa.text(
                    "UPDATE og_field_source_priority SET priority = :priority "
                    "WHERE source = :source"
                ).bindparams(priority=priority, source=source)
            )
        else:
            bind.execute(
                sa.text(
                    "INSERT INTO og_field_source_priority (source, priority) "
                    "VALUES (:source, :priority)"
                ).bindparams(source=source, priority=priority)
            )


def downgrade() -> None:
    raise RuntimeError(f"Irreversible migration: {revision}")
