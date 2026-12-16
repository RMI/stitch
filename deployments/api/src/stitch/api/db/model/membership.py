from __future__ import annotations

from enum import StrEnum

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from stitch.ogsi.model.types import FacilitySrcKey

from stitch.api.entities import User as UserEntity

from .common import Base
from .mixins import TimestampMixin, UserAuditMixin
from .types import PORTABLE_BIGINT


class MembershipStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    INVALID = "INVALID"


class MembershipModel(TimestampMixin, UserAuditMixin, Base):
    __tablename__ = "facility_memberships"

    id: Mapped[int] = mapped_column(
        PORTABLE_BIGINT, primary_key=True, autoincrement=True
    )
    resource_id: Mapped[int] = mapped_column(
        ForeignKey("facility_resources.id"), nullable=False
    )
    source: Mapped[FacilitySrcKey] = mapped_column(
        String(32),
        ForeignKey("facility_source_priority.source"),
        nullable=False,
    )
    source_pk: Mapped[int] = mapped_column(
        ForeignKey("facility_sources.id"), nullable=False
    )
    status: Mapped[MembershipStatus] = mapped_column(
        default=MembershipStatus.ACTIVE, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "resource_id", "source_pk", name="uq_membership_resource_source"
        ),
    )

    @classmethod
    def create(
        cls,
        created_by: UserEntity,
        resource_id: int,
        source: FacilitySrcKey,
        source_pk: int,
        status: MembershipStatus = MembershipStatus.ACTIVE,
    ):
        return cls(
            resource_id=resource_id,
            source=source,
            source_pk=source_pk,
            status=status,
            created_by_id=created_by.id,
            last_updated_by_id=created_by.id,
        )

    def copy(self):
        return self.__class__(
            resource_id=self.resource_id,
            source=self.source,
            source_pk=self.source_pk,
            status=self.status,
            created=self.created,
            updated=self.updated,
            created_by_id=self.created_by_id,
            last_updated_by_id=self.last_updated_by_id,
        )
