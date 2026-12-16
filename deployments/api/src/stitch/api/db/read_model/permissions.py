"""The exact permission profiles the resource-state read model stores.

The read model keeps one coalesced row per resource for each of four profiles,
identified by ``permission_mask``:

    0 = PUBLIC
    1 = PUBLIC + waste_atlas
    2 = PUBLIC + lmop
    3 = PUBLIC + lmop + waste_atlas

A caller is served from the read model only when their licensed sources *exactly
equal* one of these sets. Anything else -- a partial public grant, or a source not
in any profile -- matches no profile and is refused. There is no subset or
closest-profile matching, so a stored answer can never show a caller more (or less)
than they are granted. (``None``, which only internal callers pass, means every
source; the list actions read the all-sources profile for it.)

A token's ``source:read:<key>`` for a key the code doesn't know never gets here:
``api.permissions.licensed_sources`` drops keys outside ``FacilitySrcKey``, so such a
caller is matched on their other grants. The extra key that does get here is a
source added to ``FacilitySrcKey`` but not to the sets below, which are spelled out
literally so each new source is classified deliberately. Until it is, every caller
holding it is refused (fail closed), and a drift test flags the gap.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Final

from stitch.ogsi.model.types import FacilitySrcKey

PUBLIC_SOURCES: Final[frozenset[FacilitySrcKey]] = frozenset(
    {"rmi", "ghgrp", "osm", "llm"}
)
RESTRICTED_SOURCES: Final[frozenset[FacilitySrcKey]] = frozenset(
    {"waste_atlas", "lmop"}
)

PROFILES: Final[dict[int, frozenset[FacilitySrcKey]]] = {
    0: PUBLIC_SOURCES,
    1: PUBLIC_SOURCES | {"waste_atlas"},
    2: PUBLIC_SOURCES | {"lmop"},
    3: PUBLIC_SOURCES | {"lmop", "waste_atlas"},
}

PERMISSION_MASKS: Final[tuple[int, ...]] = tuple(PROFILES)

_MASK_BY_PROFILE: Final[dict[frozenset[FacilitySrcKey], int]] = {
    sources: mask for mask, sources in PROFILES.items()
}


def read_model_mask(sources: Collection[FacilitySrcKey] | None) -> int | None:
    """The mask whose profile exactly equals ``sources``, else ``None`` (no profile)."""
    if sources is None:
        return None
    return _MASK_BY_PROFILE.get(frozenset(sources))


def visible_sources_for_mask(mask: int) -> frozenset[FacilitySrcKey]:
    """The exact source set a mask's rows are coalesced over."""
    return PROFILES[mask]
