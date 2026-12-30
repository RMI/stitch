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
NDSrcKey = Literal["nd"]
NMSrcKey = Literal["nm"]
CASrcKey = Literal["ca"]
AKSrcKey = Literal["ak"]
BRASrcKey = Literal["bra"]
PASrcKey = Literal["pa"]
OHSrcKey = Literal["oh"]
UTSrcKey = Literal["ut"]
OKSrcKey = Literal["ok"]
WVSrcKey = Literal["wv"]
IRQSrcKey = Literal["irq"]
NGASrcKey = Literal["nga"]
BOEMSrcKey = Literal["boem"]
MEXSrcKey = Literal["mex"]
SKSrcKey = Literal["sk"]
KAZSrcKey = Literal["kaz"]
MBSrcKey = Literal["mb"]
USGSSrcKey = Literal["usgs"]
MTSrcKey = Literal["mt"]
NATCSrcKey = Literal["natc"]
EIASrcKey = Literal["eia"]
MISrcKey = Literal["mi"]
KSSrcKey = Literal["ks"]
NYSrcKey = Literal["ny"]
FLSrcKey = Literal["fl"]
ONTSrcKey = Literal["ont"]
COLSrcKey = Literal["col"]
GBRSrcKey = Literal["gbr"]
AUSSrcKey = Literal["aus"]
ITASrcKey = Literal["ita"]
ARGSrcKey = Literal["arg"]
EITISrcKey = Literal["eiti"]
RUSSrcKey = Literal["rus"]
AAPGSrcKey = Literal["aapg"]
CIASrcKey = Literal["cia"]


OGSISrcKey = Literal[
    "gem",
    "wm",
    "rmi",
    "llm",
    "ccr",
    "alb",
    "bc",
    "nor",
    "tx",
    "la",
    "wy",
    "co",
    "nd",
    "nm",
    "ca",
    "ak",
    "bra",
    "pa",
    "oh",
    "ut",
    "ok",
    "wv",
    "irq",
    "nga",
    "boem",
    "mex",
    "sk",
    "kaz",
    "mb",
    "usgs",
    "mt",
    "natc",
    "eia",
    "mi",
    "ks",
    "ny",
    "fl",
    "ont",
    "col",
    "gbr",
    "aus",
    "ita",
    "arg",
    "eiti",
    "rus",
    "aapg",
    "cia",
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
