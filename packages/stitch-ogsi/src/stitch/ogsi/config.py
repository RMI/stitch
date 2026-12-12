from __future__ import annotations

import types
from dataclasses import dataclass, field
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
_SCALAR_STORAGE: dict[type, FieldStorage] = {
    str: "text",
    int: "integer",
    float: "number",
}


@dataclass(frozen=True)
class SourceDefinition:
    key: str
    label: str
    color: str
    visibility: str


@dataclass(frozen=True)
class FieldOptions:
    label: str | None = None
    filterable: bool = False
    sortable: bool = False
    searchable: bool = False
    ai_fillable: bool = False


@dataclass(frozen=True)
class FieldDefinition:
    name: str
    label: str
    storage: FieldStorage
    filterable: bool = False
    sortable: bool = False
    searchable: bool = False
    ai_fillable: bool = False


def fields_from_model(model: type[BaseModel]) -> tuple[FieldDefinition, ...]:
    """Include every model field in the list, in declaration order."""
    definitions = []
    for name, info in model.model_fields.items():
        options = _field_options_for(name, info.metadata)
        definitions.append(
            FieldDefinition(
                name=name,
                label=options.label or name.replace("_", " ").capitalize(),
                storage=_storage_for(name, info.annotation),
                filterable=options.filterable,
                sortable=options.sortable,
                searchable=options.searchable,
                ai_fillable=options.ai_fillable,
            )
        )
    return tuple(definitions)


def _field_options_for(name: str, metadata: list[Any]) -> FieldOptions:
    found = [item for item in metadata if isinstance(item, FieldOptions)]
    if len(found) > 1:
        raise ValueError(f"{name}: more than one FieldOptions marker")
    return found[0] if found else FieldOptions()


def _storage_for(name: str, annotation: Any) -> FieldStorage:
    if get_origin(annotation) in (Union, types.UnionType):
        non_null = [arg for arg in get_args(annotation) if arg is not types.NoneType]
        if len(non_null) != 1:
            raise TypeError(f"{name}: unsupported union type {annotation!r}")
        annotation = non_null[0]

    if get_origin(annotation) is Annotated:
        annotation = get_args(annotation)[0]

    if isinstance(annotation, type) and annotation in _SCALAR_STORAGE:
        return _SCALAR_STORAGE[annotation]

    origin = get_origin(annotation)
    if origin is Literal:
        return "enum"
    if origin is list:
        (item,) = get_args(annotation)
        if isinstance(item, type) and issubclass(item, BaseModel):
            return "nested"

    raise TypeError(f"{name}: no storage kind for type {annotation!r}")


class AllFieldOptions(FieldOptions):
    def __init__(self, label: str | None = None):
        super().__init__(
            label=label,
            filterable=True,
            sortable=True,
            searchable=True,
            ai_fillable=True,
        )


class OilGasFieldBase_(BaseModel):
    """Copy of ``stitch.ogsi.model.og_field.OilGasFieldBase`` with field options.

    Kept separate so the sector config can be tried out without changing the
    model the API and DB use.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(use_attribute_docstrings=True)

    name: Annotated[str | None, AllFieldOptions()] = Field(min_length=1)
    """Primary name of the resource."""

    country: Annotated[
        CountryCodeAlpha3 | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ]
    """ISO 3166-1 alpha-3 country code."""

    latitude: Annotated[Latitude | None, FieldOptions(sortable=True)] = None
    """Latitude in WGS84 coordinate system."""

    longitude: Annotated[Longitude | None, FieldOptions(sortable=True)] = None
    """Longitude in WGS84 coordinate system."""

    name_local: Annotated[str | None, AllFieldOptions(label="Local name")] = None
    """Name in local script if different from primary name."""

    state_province: Annotated[str | None, AllFieldOptions(label="State/Province")] = (
        None
    )
    """State or province where the resource is located."""

    region: Annotated[str | None, AllFieldOptions()] = None
    """Geographic or administrative region."""

    basin: Annotated[str | None, AllFieldOptions()] = None
    """Geological basin name."""

    owners: list[OilGasOwner] | None = None
    """List of owners and their ownership stakes."""

    operators: list[OilGasOperator] | None = None
    """List of operators and their operating stakes."""

    location_type: Annotated[
        LocationType | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ] = None
    """Whether the resource is onshore or offshore."""

    production_conventionality: Annotated[
        ProductionConventionality | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ] = None
    """Production conventionality classification."""

    primary_hydrocarbon_group: Annotated[
        PrimaryHydrocarbonGroup | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ] = None
    """Primary hydrocarbon type aligned with OGSI nomenclature."""

    reservoir_formation: Annotated[str | None, FieldOptions(ai_fillable=True)] = None
    """Name or description of the reservoir formation."""

    discovery_year: Annotated[
        Year | None, FieldOptions(sortable=True, ai_fillable=True)
    ] = None
    """Year of discovery."""

    production_start_year: Annotated[
        Year | None, FieldOptions(sortable=True, ai_fillable=True)
    ] = None
    """Actual or planned year of first production."""

    fid_year: Annotated[
        Year | None, FieldOptions(label="FID year", sortable=True, ai_fillable=True)
    ] = None
    """Year of final investment decision."""

    field_status: Annotated[
        FieldStatus | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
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
    fields: tuple[FieldDefinition, ...] = field(init=False)
    ai: AIConfig

    def __post_init__(self) -> None:
        source_keys = [source.key for source in self.sources]
        if len(source_keys) != len(set(source_keys)):
            raise ValueError(f"{self.key}: duplicate source keys in {source_keys}")

        object.__setattr__(self, "fields", fields_from_model(self.resource_model))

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
