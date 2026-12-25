"""add mt, natc and eia source priorities

Revision ID: d5f8b1c3e6a9
Revises: c2e6a9d4f7b1
Create Date: 2026-12-24 00:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "d5f8b1c3e6a9"
down_revision = "c2e6a9d4f7b1"
branch_labels = None
depends_on = None

_REV_SOURCE_PRIORITY = (
    "rmi",
    "wm",
    "ccr",
    "bc",
    "alb",
    "sk",
    "mb",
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
    "mt",
    "boem",
    "bra",
    "mex",
    "kaz",
    "irq",
    "nga",
    "usgs",
    "natc",
    "eia",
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
