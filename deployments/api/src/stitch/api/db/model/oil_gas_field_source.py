from __future__ import annotations

from typing import Any, ClassVar

from pydantic import TypeAdapter
from sqlalchemy.orm import Mapped, mapped_column, relationship
from stitch.ogsi.model import FacilitySource
from stitch.ogsi.model.types import FacilitySrcKey

from stitch.api.db.model.types import PORTABLE_BIGINT, StitchJson
from stitch.api.entities import User

from .common import Base
from .mixins import TimestampMixin, UserAuditMixin
from .oil_gas_field_source_value import ATTRIBUTE_NAMES, FacilitySourceValueModel


class FacilitySourceModel(TimestampMixin, UserAuditMixin, Base):
    """Header for a single waste facility source record.

    Identity + raw payload only; the coalesced attributes live in long form on
    ``facility_source_values`` (``values`` relationship).
    """

    type_adapter: ClassVar[TypeAdapter[FacilitySource]] = TypeAdapter(FacilitySource)

    __tablename__: str = "facility_sources"

    id: Mapped[int] = mapped_column(
        PORTABLE_BIGINT, primary_key=True, autoincrement=True
    )

    # SqlAlchemy will translate the Literal type into an Enum.
    source: Mapped[FacilitySrcKey] = mapped_column(nullable=False)

    # Raw, non-coalesced original payload.
    source_record: Mapped[dict[str, Any]] = mapped_column(StitchJson, nullable=False)

    # Long-form coalesced attributes; eager-loaded so as_entity() stays sync.
    values: Mapped[list[FacilitySourceValueModel]] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @classmethod
    def create_from_entity(cls, ent: FacilitySource, created_by: User):
        return cls._build(ent, created_by_id=created_by.id)

    @classmethod
    def from_entity(cls, entity: FacilitySource):
        return cls._build(entity)

    @classmethod
    def _build(cls, ent: FacilitySource, created_by_id: int | None = None):
        dumped = ent.model_dump(mode="json")
        kwargs: dict[str, Any] = {
            "source": dumped["source"],
            "source_record": dumped["source_record"],
        }
        if created_by_id is not None:
            kwargs["created_by_id"] = created_by_id
            kwargs["last_updated_by_id"] = created_by_id
        header = cls(**kwargs)
        # Absent and empty-string attributes are both "unset": no value row is
        # written (empty strings are dropped here, not persisted and filtered
        # out later). The raw payload survives verbatim on ``source_record``.
        header.values = [
            FacilitySourceValueModel.from_attribute(colname, value)
            for colname in ATTRIBUTE_NAMES
            if (value := dumped.get(colname)) is not None and value != ""
        ]
        return header

    def as_entity(self) -> FacilitySource:
        # Materialize absent attributes as None (the long table is dense).
        data: dict[str, Any] = {colname: None for colname in ATTRIBUTE_NAMES}
        data.update(
            id=self.id,
            source=self.source,
            source_record=self.source_record,
        )
        for value in self.values:
            colname, py_value = value.to_attribute()
            data[colname] = py_value
        return self.__class__.type_adapter.validate_python(data)
