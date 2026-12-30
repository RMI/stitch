"""add col, gbr, aus, ita, arg and eiti source priorities

Revision ID: b4d9e2a7c5f3
Revises: f2b7d9a4c1e8
Create Date: 2026-12-25 00:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "b4d9e2a7c5f3"
down_revision = "f2b7d9a4c1e8"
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
    "ont",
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
    "mi",
    "ks",
    "ny",
    "fl",
    "boem",
    "bra",
    "mex",
    "kaz",
    "irq",
    "nga",
    "col",
    "gbr",
    "aus",
    "ita",
    "arg",
    "eiti",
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
