import textwrap
from collections.abc import Mapping, Sequence
from typing import ClassVar, final
from stitch.ogsi.model import OGSISrcKey
from stitch.ogsi.model.og_field import OilGasFieldBase

_SOURCE_PRIORITY = ("rmi", "wm", "ccr", "bc", "alb", "nor", "gem", "llm")


class LLMConfig:
    system_prompt: str
    fillable_fields: Sequence[str]
    instructions: Sequence[str]

    def __init__(self):
        self.system_prompt = textwrap.dedent("""/
            You infer one oil and gas field value from Stitch data. 
            Use public web search evidence when needed. 
            Respond using exactly two lines in this format:
            VALUE: <value or null>
            RATIONALE: <one short sentence>
            Do not output JSON. Do not add any extra lines.
        """)

        self.fillable_fields = [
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
        ]

        self.instructions = [
            "Use only the provided coalesced_resource and source_records.",
            "Use web search to find publicly available evidence for the requested value.",
            "If you cannot support the value with one or more public citations, return VALUE: null.",
            "Return VALUE: null when the value cannot be inferred from the provided data.",
            "Do not use outside knowledge.",
            "Do not return a value for any field except the requested field.",
        ]


class OGSISectorConfiguration:
    resource_model_class: type
    visibility: Mapping[OGSISrcKey, str]
    route_name: str
    llm_config: LLMConfig
    filterable_fields: Sequence[str]
    queryable_fields: Sequence[str]
    sortable_fields: Sequence[str]
    default_priorities: Sequence[OGSISrcKey]

    def __init__(self):
        self.resource_model_class = OilGasFieldBase
        self.visibility = {
            "wm": "licensed:wm",
            "ccr": "licensed:ccr",
            "alb": "public",
            "bc": "public",
            "gem": "public",
            "llm": "public",
            "rmi": "public",
        }
        self.route_name = "oil-gas-fields"
        self.llm_config = LLMConfig()
        self.default_priorities = _SOURCE_PRIORITY
        self.filterable_fields = [
            "id",
            "name",
            "name_local",
            "basin",
            "state_province",
            "region",
            "country",
            "field_status",
            "location_type",
            "production_conventionality",
            "primary_hydrocarbon_group",
        ]
        self.sortable_fields = [
            "name",
            "name_local",
            "basin",
            "state_province",
            "region",
            "id",
            "country",
            "field_status",
            "location_type",
            "production_conventionality",
            "primary_hydrocarbon_group",
            "discovery_year",
            "production_start_year",
            "fid_year",
            "latitude",
            "longitude",
            "resource_id",
        ]
        self.queryable_fields = [
            "name",
            "name_local",
            "basin",
            "state_province",
            "region",
        ]
