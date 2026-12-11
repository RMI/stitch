from __future__ import annotations

import types
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Annotated, Any, ClassVar, Literal, Union, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field

from stitch.core.models import CountryCodeAlpha3, Latitude, Longitude, Year
from stitch.ogsi.model import SOURCE_PRIORITY
from stitch.ogsi.model.og_field import OilGasOperator, OilGasOwner
from stitch.ogsi.model.types import (
    FieldStatus,
    LocationType,
    PrimaryHydrocarbonGroup,
    ProductionConventionality,
)

FieldStorage = Literal["text", "integer", "number", "enum", "nested"]


@dataclass(frozen=True)
class SourceDefinition:
    key: str
    label: str
    color: str
    visibility: str


@dataclass(frozen=True)
class QueryOptions:
    """What the list endpoint can do with a model field.

    Attach it in the field's type: ``Annotated[str | None, QueryOptions(...)]``.
    Pydantic keeps it on ``FieldInfo.metadata`` and otherwise ignores it.
    """

    filterable: bool = False
    sortable: bool = False
    searchable: bool = False


@dataclass(frozen=True)
class FieldDefinition:
    name: str
    label: str
    storage: FieldStorage
    filterable: bool = False
    sortable: bool = False
    searchable: bool = False
    list_column: bool = False
    ai_fillable: bool = False


def fields_from_model(
    model: type[BaseModel],
    *,
    labels: Mapping[str, str] | None = None,
    list_columns: Collection[str] = (),
    ai_fillable: Collection[str] = (),
) -> tuple[FieldDefinition, ...]:
    """One ``FieldDefinition`` per model field, in model order.

    Storage comes from the field's type and query options from its
    ``QueryOptions`` marker (none means not queryable). Labels default to the
    field name in sentence case; pass ``labels`` only for names that read badly
    that way.
    """
    labels = labels or {}
    model_field_names = set(model.model_fields)
    for option, names in {
        "labels": labels,
        "list_columns": list_columns,
        "ai_fillable": ai_fillable,
    }.items():
        unknown = set(names) - model_field_names
        if unknown:
            raise ValueError(
                f"{option}: fields not on {model.__name__}: {sorted(unknown)}"
            )

    definitions = []
    for name, info in model.model_fields.items():
        query = _query_options_for(name, info.metadata)
        definitions.append(
            FieldDefinition(
                name=name,
                label=labels.get(name, name.replace("_", " ").capitalize()),
                storage=_storage_for(name, info.annotation),
                filterable=query.filterable,
                sortable=query.sortable,
                searchable=query.searchable,
                list_column=name in list_columns,
                ai_fillable=name in ai_fillable,
            )
        )
    return tuple(definitions)


def _query_options_for(name: str, metadata: list[Any]) -> QueryOptions:
    found = [item for item in metadata if isinstance(item, QueryOptions)]
    if len(found) > 1:
        raise ValueError(f"{name}: more than one QueryOptions marker")
    return found[0] if found else QueryOptions()


def _storage_for(name: str, annotation: Any) -> FieldStorage:
    if get_origin(annotation) in (Union, types.UnionType):
        non_null = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(non_null) != 1:
            raise TypeError(f"{name}: unsupported union type {annotation!r}")
        annotation = non_null[0]

    if get_origin(annotation) is Annotated:
        annotation = get_args(annotation)[0]

    if get_origin(annotation) is Literal:
        return "enum"
    if annotation is str:
        return "text"
    if annotation is int:
        return "integer"
    if annotation is float:
        return "number"
    if get_origin(annotation) is list:
        (item,) = get_args(annotation)
        if isinstance(item, type) and issubclass(item, BaseModel):
            return "nested"

    raise TypeError(f"{name}: no storage kind for type {annotation!r}")


class OilGasFieldBase_(BaseModel):
    """Copy of ``stitch.ogsi.model.og_field.OilGasFieldBase`` with query options.

    Kept separate so the sector config can be tried out without changing the
    model the API and DB use.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(use_attribute_docstrings=True)

    name: Annotated[
        str | None, QueryOptions(filterable=True, sortable=True, searchable=True)
    ] = Field(min_length=1)
    """Primary name of the resource."""

    country: Annotated[
        CountryCodeAlpha3 | None, QueryOptions(filterable=True, sortable=True)
    ]
    """ISO 3166-1 alpha-3 country code."""

    latitude: Annotated[Latitude | None, QueryOptions(sortable=True)] = None
    """Latitude in WGS84 coordinate system."""

    longitude: Annotated[Longitude | None, QueryOptions(sortable=True)] = None
    """Longitude in WGS84 coordinate system."""

    name_local: Annotated[
        str | None, QueryOptions(filterable=True, sortable=True, searchable=True)
    ] = None
    """Name in local script if different from primary name."""

    state_province: Annotated[
        str | None, QueryOptions(filterable=True, sortable=True, searchable=True)
    ] = None
    """State or province where the resource is located."""

    region: Annotated[
        str | None, QueryOptions(filterable=True, sortable=True, searchable=True)
    ] = None
    """Geographic or administrative region."""

    basin: Annotated[
        str | None, QueryOptions(filterable=True, sortable=True, searchable=True)
    ] = None
    """Geological basin name."""

    owners: list[OilGasOwner] | None = None
    """List of owners and their ownership stakes."""

    operators: list[OilGasOperator] | None = None
    """List of operators and their operating stakes."""

    location_type: Annotated[
        LocationType | None, QueryOptions(filterable=True, sortable=True)
    ] = None
    """Whether the resource is onshore or offshore."""

    production_conventionality: Annotated[
        ProductionConventionality | None, QueryOptions(filterable=True, sortable=True)
    ] = None
    """Production conventionality classification."""

    primary_hydrocarbon_group: Annotated[
        PrimaryHydrocarbonGroup | None, QueryOptions(filterable=True, sortable=True)
    ] = None
    """Primary hydrocarbon type aligned with OGSI nomenclature."""

    reservoir_formation: str | None = None
    """Name or description of the reservoir formation."""

    discovery_year: Annotated[Year | None, QueryOptions(sortable=True)] = None
    """Year of discovery."""

    production_start_year: Annotated[Year | None, QueryOptions(sortable=True)] = None
    """Actual or planned year of first production."""

    fid_year: Annotated[Year | None, QueryOptions(sortable=True)] = None
    """Year of final investment decision."""

    field_status: Annotated[
        FieldStatus | None, QueryOptions(filterable=True, sortable=True)
    ] = None
    """Current status of the field."""


@dataclass(frozen=True)
class AIConfig:
    task: str
    system_prompt: str
    instructions: tuple[str, ...]


@dataclass(frozen=True)
class SectorDefinition:
    key: str
    label: str
    route: str
    resource_model: type[BaseModel]
    sources: tuple[SourceDefinition, ...]
    fields: tuple[FieldDefinition, ...]
    ai: AIConfig

    def __post_init__(self) -> None:
        source_keys = [source.key for source in self.sources]
        if len(source_keys) != len(set(source_keys)):
            raise ValueError(f"{self.key}: duplicate source keys in {source_keys}")

        field_names = [field.name for field in self.fields]
        if len(field_names) != len(set(field_names)):
            raise ValueError(f"{self.key}: duplicate field names in {field_names}")

        unknown = set(field_names) - set(self.resource_model.model_fields)
        if unknown:
            raise ValueError(
                f"{self.key}: fields not on {self.resource_model.__name__}: "
                f"{sorted(unknown)}"
            )

    @property
    def default_priority(self) -> tuple[str, ...]:
        return tuple(source.key for source in self.sources)


_OGSI_SOURCES_BY_KEY = {
    source.key: source
    for source in (
        SourceDefinition("rmi", "RMI", "#ffcb00", "public"),
        SourceDefinition("wm", "Woodmac", "#7b76ad", "licensed:wm"),
        SourceDefinition("ccr", "C&C Reservoirs", "#f2994a", "licensed:ccr"),
        SourceDefinition("bc", "BC Energy Regulator", "#27ae60", "public"),
        SourceDefinition("alb", "Alberta Energy Regulator", "#eb5757", "public"),
        SourceDefinition("nor", "Norwegian Offshore Directorate", "#c14ea3", "public"),
        SourceDefinition("gem", "GEM", "#45cfcc", "public"),
        SourceDefinition("llm", "LLM", "#529cba", "public"),
    )
}

OGSI_SECTOR = SectorDefinition(
    key="ogsi",
    label="Oil & gas fields",
    route="oil-gas-fields",
    resource_model=OilGasFieldBase_,
    sources=tuple(_OGSI_SOURCES_BY_KEY[key] for key in SOURCE_PRIORITY),
    fields=fields_from_model(
        OilGasFieldBase_,
        labels={
            "name_local": "Local name",
            "state_province": "State/Province",
            "fid_year": "FID year",
        },
        list_columns=(
            "name",
            "country",
            "state_province",
            "region",
            "basin",
            "field_status",
            "primary_hydrocarbon_group",
        ),
        ai_fillable=(
            "name",
            "name_local",
            "country",
            "basin",
            "region",
            "state_province",
            "reservoir_formation",
            "discovery_year",
            "fid_year",
            "production_start_year",
            "location_type",
            "field_status",
            "primary_hydrocarbon_group",
            "production_conventionality",
        ),
    ),
    ai=AIConfig(
        task="Infer one oil and gas field value from the provided Stitch record context.",
        system_prompt=(
            "You infer one oil and gas field value from Stitch data. "
            "Use public web search evidence when needed. "
            "Respond using exactly two lines in this format:\n"
            "VALUE: <value or null>\n"
            "RATIONALE: <one short sentence>\n"
            "Do not output JSON. Do not add any extra lines."
        ),
        instructions=(
            "Use only the provided coalesced_resource and source_records.",
            "Use web search to find publicly available evidence for the requested value.",
            "If you cannot support the value with one or more public citations, return VALUE: null.",
            "Return VALUE: null when the value cannot be inferred from the provided data.",
            "Do not use outside knowledge.",
            "Do not return a value for any field except the requested field.",
        ),
    ),
)
