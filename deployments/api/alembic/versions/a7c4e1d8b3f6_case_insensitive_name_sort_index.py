"""make the resource-state name index case-insensitive

Revision ID: a7c4e1d8b3f6
Revises: e9b3c5a7d2f4
Create Date: 2026-12-24 00:00:00.000000

The field list now sorts names ignoring case (``lower(name)``, then ``name``,
then ``resource_id``). Rebuild ``ix_resource_state_mask_name`` to match, so the
default sort still reads a page straight from the index.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "a7c4e1d8b3f6"
down_revision = "e9b3c5a7d2f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_resource_state_mask_name", table_name="og_field_resource_state")
    op.create_index(
        "ix_resource_state_mask_name",
        "og_field_resource_state",
        ["permission_mask", sa.text("lower(name)"), "name", "resource_id"],
    )


def downgrade() -> None:
    raise RuntimeError(f"Irreversible migration: {revision}")
