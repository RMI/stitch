from typing import Literal

RMISrcKey = Literal["rmi"]
GHGRPSrcKey = Literal["ghgrp"]
LMOPSrcKey = Literal["lmop"]
WasteAtlasSrcKey = Literal["waste_atlas"]
OSMSrcKey = Literal["osm"]
LLMSrcKey = Literal["llm"]


FacilitySrcKey = Literal["rmi", "ghgrp", "lmop", "waste_atlas", "osm", "llm"]

# Allowed values follow WasteMAP's StandardizedFacilityTableSpecification.md.
FacilityType = Literal[
    "Sanitary Landfill",
    "Controlled Dumpsite",
    "Dumpsite",
    "Incineration Facility",
    "Transfer Station",
    "Recycling Center",
    "Not a Waste Facility",
    "Non-Municipal Waste Landfill",
]

FacilityStatus = Literal["Active", "Inactive"]

WasteDepth = Literal["<=5m", ">5m"]
