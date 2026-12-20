from typing import Literal

GEMSrcKey = Literal["gem"]
WMSrcKey = Literal["wm"]
RMISrcKey = Literal["rmi"]
LLMSrcKey = Literal["llm"]
CCRSrcKey = Literal["ccr"]
BCSrcKey = Literal["bc"]
ALBSrcKey = Literal["alb"]
NORSrcKey = Literal["nor"]
TXSrcKey = Literal["tx"]
LASrcKey = Literal["la"]
WYSrcKey = Literal["wy"]
COSrcKey = Literal["co"]


OGSISrcKey = Literal[
    "gem", "wm", "rmi", "llm", "ccr", "alb", "bc", "nor", "tx", "la", "wy", "co"
]

LocationType = Literal["Onshore", "Offshore", "Unknown"]


ProductionConventionality = Literal[
    "Conventional", "Unconventional", "Mixed", "Unknown"
]


PrimaryHydrocarbonGroup = Literal[
    "Ultra-Light Oil",
    "Light Oil",
    "Medium Oil",
    "Heavy Oil",
    "Extra-Heavy Oil",
    "Dry Gas",
    "Wet Gas",
    "Acid Gas",
    "Condensate",
    "Mixed",
    "Unknown",
]

FieldStatus = Literal["Producing", "Non-Producing", "Abandoned", "Planned"]
