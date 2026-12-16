"""A small deterministic dataset covering what can change a coalesced answer.

Default source priority is ghgrp > lmop > waste_atlas > osm > llm.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from stitch.api.db import og_field_resource_actions as resource_actions
from stitch.api.db.model import (
    MembershipModel,
    MembershipStatus,
    FacilityResourceSourcePriority,
    FacilityResourceState,
    ResourceModel,
)
from stitch.api.db.model.oil_gas_field_source_value import ATTRIBUTE_NAMES
from stitch.api.entities import User
from tests.utils import make_source_model


@dataclass(frozen=True)
class Dataset:
    alpha: int  # public sources only; competing names; text + numeric values
    beta: int  # lmop outranks osm for name
    gamma: int  # waste_atlas outranks osm for operator; waste_atlas alone supplies name_translated
    delta: int  # lmop only: an all-null shell for profiles without lmop
    epsilon: int  # per-resource overrides invert the default order
    empty: int  # active membership whose source has no values
    inactive: int  # only an inactive membership: not listable
    bare: int  # no memberships: not listable
    merged: int  # current resource created by merging zeta_a + zeta_b
    zeta_a: int  # merged away
    zeta_b: int  # merged away

    @property
    def listable(self) -> set[int]:
        return {
            self.alpha,
            self.beta,
            self.gamma,
            self.delta,
            self.epsilon,
            self.empty,
            self.merged,
        }


async def new_resource(session: AsyncSession, user: User) -> int:
    resource = ResourceModel.create(created_by=user)
    session.add(resource)
    await session.flush()
    return resource.id


async def attach(
    session: AsyncSession,
    user: User,
    resource_id: int,
    source: str,
    *,
    status: MembershipStatus = MembershipStatus.ACTIVE,
    **attrs: Any,
) -> int:
    """Create a source with ``attrs`` and attach it directly (no action hooks)."""
    model = make_source_model(source=source, created_by_id=user.id, **attrs)
    session.add(model)
    await session.flush()
    session.add(
        MembershipModel.create(
            created_by=user,
            resource_id=resource_id,
            source=model.source,
            source_pk=model.id,
            status=status,
        )
    )
    await session.flush()
    return model.id


def override(
    user: User, resource_id: int, source: str, source_pk: int, field: str, rank: int
) -> FacilityResourceSourcePriority:
    return FacilityResourceSourcePriority.create(
        created_by=user,
        resource_id=resource_id,
        source=source,
        source_pk=source_pk,
        colname=field,
        priority=rank,
    )


async def seed_dataset(session: AsyncSession, user: User) -> Dataset:
    """Seed the dataset and commit it, with no read-model state."""
    alpha = await new_resource(session, user)
    await attach(
        session,
        user,
        alpha,
        "osm",
        name="Alpha GEM",
        country="USA",
        operator="Permian",
        latitude=31.5,
        opening_year=1921,
        owner="Acme",
    )
    await attach(
        session,
        user,
        alpha,
        "ghgrp",
        name="Alpha RMI",
        name_translated="Alpha (translated)",
        facility_status="Active",
    )

    beta = await new_resource(session, user)
    await attach(session, user, beta, "osm", name="Beta GEM", country="SAU")
    await attach(
        session,
        user,
        beta,
        "lmop",
        name="Beta WM",
        operator="Aramco",
        year=1951,
    )

    gamma = await new_resource(session, user)
    await attach(session, user, gamma, "llm", name="Gamma", country="NOR")
    await attach(
        session,
        user,
        gamma,
        "waste_atlas",
        name_translated="Gamma (translated)",
        operator="Viking",
        closing_year=1970,
    )
    await attach(session, user, gamma, "osm", owner="Rogaland", operator="OSM Operator")

    delta = await new_resource(session, user)
    await attach(session, user, delta, "lmop", name="Delta", country="GBR")

    epsilon = await new_resource(session, user)
    bc = await attach(
        session, user, epsilon, "ghgrp", name="Epsilon GHGRP", country="CAN"
    )
    nor = await attach(session, user, epsilon, "osm", name="Epsilon OSM")
    wm = await attach(session, user, epsilon, "lmop", operator="WM Basin")
    ccr = await attach(session, user, epsilon, "waste_atlas", operator="CCR Basin")
    session.add_all(
        [
            override(user, epsilon, "osm", nor, "name", 0),
            override(user, epsilon, "ghgrp", bc, "name", 1),
            override(user, epsilon, "waste_atlas", ccr, "operator", 0),
            override(user, epsilon, "lmop", wm, "operator", 1),
        ]
    )

    empty = await new_resource(session, user)
    await attach(session, user, empty, "osm")

    inactive = await new_resource(session, user)
    await attach(
        session,
        user,
        inactive,
        "osm",
        name="Inactive",
        status=MembershipStatus.INACTIVE,
    )

    bare = await new_resource(session, user)

    zeta_a = await new_resource(session, user)
    await attach(session, user, zeta_a, "osm", name="Zeta", country="IND")
    zeta_b = await new_resource(session, user)
    await attach(session, user, zeta_b, "ghgrp", name="Zeta RMI", longitude=78.9)
    merged = await resource_actions.apply_resource_merge(
        session, user, [zeta_a, zeta_b]
    )
    assert merged.id is not None

    # The merge action maintains read-model state as it goes; start every test
    # from an empty read model instead, as after the schema migration.
    await session.execute(delete(FacilityResourceState))
    await session.commit()
    return Dataset(
        alpha=alpha,
        beta=beta,
        gamma=gamma,
        delta=delta,
        epsilon=epsilon,
        empty=empty,
        inactive=inactive,
        bare=bare,
        merged=merged.id,
        zeta_a=zeta_a,
        zeta_b=zeta_b,
    )


async def dump_state(session: AsyncSession) -> dict[tuple[int, int], dict[str, Any]]:
    """Every stored row as ``(resource_id, mask) -> {field..., provenance}``."""
    # Plain table rows, not ORM entities, so nothing stale comes from the
    # session's identity map.
    rows = (await session.execute(select(FacilityResourceState.__table__))).all()
    return {
        (row.resource_id, row.permission_mask): {
            **{field: getattr(row, field) for field in ATTRIBUTE_NAMES},
            "provenance": row.provenance,
        }
        for row in rows
    }
