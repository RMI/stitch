from __future__ import annotations
from collections.abc import Collection, Mapping
from stitch.ogsi.model import OGSISrcKey
from typing import ClassVar, Any
from stitch.api.db.model.types import (
    PORTABLE_BIGINT,
    PORTABLE_FLOAT,
    PORTABLE_JSON_NULL,
)
from uuid import UUID


from sqlalchemy import (
    ForeignKey,
    Index,
    Uuid,
    UniqueConstraint,
    Table,
    Column,
    String,
    CheckConstraint,
    ForeignKeyConstraint,
    CTE,
    Select,
    and_,
    exists,
    func,
    select,
)
from sqlalchemy.orm import (
    LoaderCriteriaOption,
    Mapped,
    QueryableAttribute,
    declared_attr,
    foreign,
    mapped_column,
    relationship,
    with_loader_criteria,
)

from .base import Base


class IntIdMixin:
    id: Mapped[int] = mapped_column(
        PORTABLE_BIGINT, primary_key=True, autoincrement=True
    )


class OilGasFieldAttributes(IntIdMixin, Base):
    __tablename__ = "oil_gas_field_attributes"

    attribute_name: Mapped[str] = mapped_column(String(50), nullable=False)


class OilGasFieldSourceValue(IntIdMixin, Base):
    __tablename__ = "oil_gas_field_source_values"

    source_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("oil_gas_field_sources.id"), nullable=False
    )
    attribute_id: Mapped[int] = mapped_column(
        PORTABLE_BIGINT,
        ForeignKey("oil_gas_field_attributes.id"),
        nullable=False,
    )
    value_text: Mapped[str | None] = mapped_column(String, nullable=True)
    value_num: Mapped[float | None] = mapped_column(PORTABLE_FLOAT, nullable=True)
    value_json: Mapped[Any | None] = mapped_column(PORTABLE_JSON_NULL, nullable=True)

    __table_args__ = (
        UniqueConstraint("source_id", "attribute_id", name="uq_source_value_attr_id"),
        UniqueConstraint("id", "attribute_id", name="uq_source_value_id_attr_id"),
        CheckConstraint(
            "(CASE WHEN value_text IS NOT NULL THEN 1 ELSE 0 END"
            " + CASE WHEN value_num IS NOT NULL THEN 1 ELSE 0 END"
            " + CASE WHEN value_json IS NOT NULL THEN 1 ELSE 0 END) = 1",
            name="ck_source_value_exactly_one",
        ),
        CheckConstraint(
            "value_text <> ''",
            name="ck_source_value_text_nonempty",
        ),
        Index("ix_source_value_attr_text", "attribute_id", "value_text"),
        Index("ix_source_value_attr_num", "attribute_id", "value_num"),
    )


class OilGasFieldSource(Base):
    __tablename__ = "oil_gas_field_sources"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    origin: Mapped[OGSISrcKey] = mapped_column(nullable=False)
    visibility: Mapped[str] = mapped_column(String(100), nullable=False)

    values: Mapped[list[OilGasFieldSourceValue]] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class OilGasFieldResourceAttributePriority(Base):
    __tablename__ = "oil_gas_field_resource_attr_priorities"

    attribute_id: Mapped[int] = mapped_column(PORTABLE_BIGINT, nullable=False)
    resource_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("oil_gas_field_resources.id", name="fk_priority_resource"),
        primary_key=True,
    )
    source_value_id: Mapped[int] = mapped_column(PORTABLE_BIGINT, primary_key=True)
    priority: Mapped[int] = mapped_column(nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "resource_id", "attribute_id", "priority", name="uq_resource_attr_priority"
        ),
        ForeignKeyConstraint(
            ["source_value_id", "attribute_id"],
            [OilGasFieldSourceValue.id, OilGasFieldSourceValue.attribute_id],
            name="fk_priority_source_value_attr",
        ),
    )


def _ranked_source_values(*columns: QueryableAttribute[Any]) -> Select[Any]:
    prio = OilGasFieldResourceAttributePriority
    rank = (
        func.row_number()
        .over(
            partition_by=(prio.resource_id, prio.attribute_id),
            order_by=prio.priority,
        )
        .label("rank")
    )
    return select(prio.resource_id, *columns, rank).join(
        OilGasFieldSourceValue,
        OilGasFieldSourceValue.id == prio.source_value_id,
    )


class OilGasFieldResource(Base):
    __resource_name__: ClassVar[str] = "oil_gas_field"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)

    @declared_attr.directive
    @classmethod
    def __tablename__(cls) -> str:
        return f"{cls.__resource_name__}_resources"

    @declared_attr
    @classmethod
    def sources(cls) -> Mapped[list[OilGasFieldSource]]:
        rel = Table(
            f"{cls.__resource_name__}_source_memberships",
            cls.metadata,
            Column("resource_id", ForeignKey(cls.id), primary_key=True),
            Column("source_id", ForeignKey(OilGasFieldSource.id), primary_key=True),
        )
        return relationship(OilGasFieldSource, secondary=rel, lazy="selectin")

    @declared_attr
    @classmethod
    def top_priority_values(cls) -> Mapped[list[OilGasFieldSourceValue]]:
        ranked = _ranked_source_values(
            OilGasFieldResourceAttributePriority.source_value_id
        ).subquery()
        return relationship(
            OilGasFieldSourceValue,
            secondary=ranked,
            primaryjoin=cls.id == foreign(ranked.c.resource_id),
            secondaryjoin=and_(
                OilGasFieldSourceValue.id == foreign(ranked.c.source_value_id),
                ranked.c.rank == 1,
            ),
            viewonly=True,
            lazy="selectin",
        )

    @declared_attr
    @classmethod
    def prioritized_values(cls) -> Mapped[list[OilGasFieldSourceValue]]:
        prio = OilGasFieldResourceAttributePriority
        return relationship(
            OilGasFieldSourceValue,
            secondary=prio.__table__,
            order_by=prio.priority,
            viewonly=True,
            lazy="selectin",
        )


def visible_source_values(visibilities: Collection[str]) -> LoaderCriteriaOption:
    visible_sources = select(OilGasFieldSource.id).where(
        OilGasFieldSource.visibility.in_(visibilities)
    )
    return with_loader_criteria(
        OilGasFieldSourceValue,
        OilGasFieldSourceValue.source_id.in_(visible_sources),
    )


def resolved_values(visibilities: Collection[str]) -> CTE:
    ranked = (
        _ranked_source_values(
            OilGasFieldAttributes.attribute_name,
            OilGasFieldSourceValue.value_text,
            OilGasFieldSourceValue.value_num,
            OilGasFieldSourceValue.value_json,
        )
        .join(
            OilGasFieldSource,
            OilGasFieldSource.id == OilGasFieldSourceValue.source_id,
        )
        .join(
            OilGasFieldAttributes,
            OilGasFieldAttributes.id
            == OilGasFieldResourceAttributePriority.attribute_id,
        )
        .where(OilGasFieldSource.visibility.in_(visibilities))
        .subquery()
    )
    return select(ranked).where(ranked.c.rank == 1).cte("resolved_values")


def select_resources_matching(
    visibilities: Collection[str], filters: Mapping[str, str | float]
) -> Select[OilGasFieldResource]:
    resolved = resolved_values(visibilities)
    stmt = select(OilGasFieldResource).options(visible_source_values(visibilities))
    for name, value in filters.items():
        column = (
            resolved.c.value_text if isinstance(value, str) else resolved.c.value_num
        )
        stmt = stmt.where(
            exists().where(
                resolved.c.resource_id == OilGasFieldResource.id,
                resolved.c.attribute_name == name,
                column == value,
            )
        )
    return stmt
