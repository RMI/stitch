"""add boem source priority and widen the source column

Revision ID: a7d3e5f9b2c4
Revises: f1c4d6b8e3a5
Create Date: 2026-12-24 00:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "a7d3e5f9b2c4"
down_revision = "f1c4d6b8e3a5"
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
    "boem",
    "bra",
    "irq",
    "nga",
    "gem",
    "llm",
)


def upgrade() -> None:
    # "boem" is the first four-letter source key; the column held three.
    op.alter_column(
        "oil_gas_field_sources",
        "source",
        existing_type=sa.String(length=3),
        type_=sa.String(length=4),
        existing_nullable=False,
    )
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
