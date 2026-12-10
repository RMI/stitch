from typing import Annotated, Literal

from pydantic import Field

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

# Areas, tonnages and emissions are never negative. stitch.core has no such type.
NonNegativeFloat = Annotated[float, Field(ge=0.0)]

# A share expressed as 0-1, as WasteMAP publishes it. stitch.core's
# FractionalPercentage is 0-100, so it can't be reused here.
Ratio01 = Annotated[float, Field(ge=0.0, le=1.0)]
