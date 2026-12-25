from __future__ import annotations

import types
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
    """
    NOTE: OilGasFieldBase is temporarily duplicated to illustrate the new annotation classes.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(use_attribute_docstrings=True)
    name: Annotated[str | None, AllFieldOptions()] = Field(min_length=1)
    country: Annotated[
        CountryCodeAlpha3 | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ]
    latitude: Annotated[Latitude | None, FieldOptions(sortable=True)] = None
    longitude: Annotated[Longitude | None, FieldOptions(sortable=True)] = None
    name_local: Annotated[str | None, AllFieldOptions(label="Local name")] = None
    state_province: Annotated[str | None, AllFieldOptions(label="State/Province")] = (
        None
    )
    region: Annotated[str | None, AllFieldOptions()] = None
    basin: Annotated[str | None, AllFieldOptions()] = None
    owners: list[OilGasOwner] | None = None
    operators: list[OilGasOperator] | None = None
    location_type: Annotated[
        LocationType | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ] = None
    production_conventionality: Annotated[
        ProductionConventionality | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ] = None
    primary_hydrocarbon_group: Annotated[
        PrimaryHydrocarbonGroup | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ] = None
    reservoir_formation: Annotated[str | None, FieldOptions(ai_fillable=True)] = None
    discovery_year: Annotated[
        Year | None, FieldOptions(sortable=True, ai_fillable=True)
    ] = None
    production_start_year: Annotated[
        Year | None, FieldOptions(sortable=True, ai_fillable=True)
    ] = None
    fid_year: Annotated[
        Year | None, FieldOptions(label="FID year", sortable=True, ai_fillable=True)
    ] = None
    field_status: Annotated[
        FieldStatus | None,
        FieldOptions(filterable=True, sortable=True, ai_fillable=True),
    ] = None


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
    ai: AIConfig

    def __post_init__(self) -> None:
        source_keys = [source.key for source in self.sources]
        if len(source_keys) != len(set(source_keys)):
            raise ValueError(f"{self.key}: duplicate source keys in {source_keys}")

    @property
    def fields(self) -> tuple[FieldDefinition, ...]:
        return fields_from_model(self.resource_model)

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
        SourceDefinition("sk", "Saskatchewan pools", "#c5b3f0", "public"),
        SourceDefinition("mb", "Manitoba", "#ff1493", "public"),
        SourceDefinition("ont", "Ontario LIO", "#660077", "public"),
        SourceDefinition("nor", "Norwegian Offshore Directorate", "#c14ea3", "public"),
        SourceDefinition("tx", "Texas Railroad Commission", "#9b51e0", "public"),
        SourceDefinition("la", "Louisiana SONRIS", "#2d9cdb", "public"),
        SourceDefinition("wy", "Wyoming State Geological Survey", "#a0522d", "public"),
        SourceDefinition("co", "Colorado ECMC", "#6fcf97", "public"),
        SourceDefinition("nd", "North Dakota DMR", "#556b2f", "public"),
        SourceDefinition("nm", "New Mexico OCD", "#b8860b", "public"),
        SourceDefinition("ca", "California CalGEM", "#0e7c86", "public"),
        SourceDefinition("ak", "Alaska AOGCC", "#708090", "public"),
        SourceDefinition("pa", "Pennsylvania DCNR/DEP", "#8e4585", "public"),
        SourceDefinition("oh", "Ohio ODNR", "#7b3f00", "public"),
        SourceDefinition("ut", "Utah DOGM", "#f78fb3", "public"),
        SourceDefinition("ok", "Oklahoma OGS/OCC", "#a8c256", "public"),
        SourceDefinition("wv", "West Virginia WVGES", "#3d405b", "public"),
        SourceDefinition("mt", "Montana MBOGC", "#ff0000", "public"),
        SourceDefinition("mi", "Michigan EGLE", "#0088ff", "public"),
        SourceDefinition("ks", "Kansas KGS", "#dd5511", "public"),
        SourceDefinition("ny", "New York DEC", "#9900ff", "public"),
        SourceDefinition("fl", "Florida DEP", "#cc0055", "public"),
        SourceDefinition("boem", "US Gulf BOEM/BSEE", "#0047ff", "public"),
        SourceDefinition("bra", "Brazil ANP", "#1f3a93", "public"),
        SourceDefinition("mex", "Mexico CNH", "#800020", "public"),
        SourceDefinition("kaz", "Kazakhstan e-Qazyna", "#111111", "public"),
        SourceDefinition("irq", "Iraq EITI", "#d2b48c", "public"),
        SourceDefinition("nga", "Nigeria (Rexer 2025)", "#145a32", "public"),
        SourceDefinition("usgs", "USGS Minerals Yearbook", "#00c800", "public"),
        SourceDefinition("natc", "NATCARB atlas", "#ff00ff", "public"),
        SourceDefinition("eia", "EIA field outlines", "#bbee00", "public"),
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
