"""add rus and aapg source priorities

Revision ID: c7e1a4d8f2b6
Revises: b4d9e2a7c5f3
Create Date: 2026-12-29 00:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "c7e1a4d8f2b6"
down_revision = "b4d9e2a7c5f3"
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
    "rus",
    "usgs",
    "natc",
    "eia",
    "gem",
    "aapg",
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
