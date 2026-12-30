from typing import Any, Annotated, Final

from pydantic import BaseModel, Field, TypeAdapter, field_validator
from stitch.core.models import (
    Resource,
    Source,
    SourceView,
    SourceRecord,
)

from .og_field import OGFieldName, OilGasFieldBase, OilGasOwner, OilGasOperator
from .types import (
    ALBSrcKey,
    BCSrcKey,
    BOEMSrcKey,
    BRASrcKey,
    OHSrcKey,
    OKSrcKey,
    PASrcKey,
    CCRSrcKey,
    AKSrcKey,
    CASrcKey,
    COSrcKey,
    EIASrcKey,
    FLSrcKey,
    GEMSrcKey,
    IRQSrcKey,
    KAZSrcKey,
    KSSrcKey,
    LASrcKey,
    LLMSrcKey,
    LocationType,
    MBSrcKey,
    MEXSrcKey,
    MISrcKey,
    MTSrcKey,
    NATCSrcKey,
    NDSrcKey,
    NGASrcKey,
    NMSrcKey,
    NORSrcKey,
    NYSrcKey,
    OGSISrcKey,
    ONTSrcKey,
    RMISrcKey,
    SKSrcKey,
    TXSrcKey,
    USGSSrcKey,
    UTSrcKey,
    WMSrcKey,
    WVSrcKey,
    WYSrcKey,
    COLSrcKey,
    GBRSrcKey,
    AUSSrcKey,
    ITASrcKey,
    ARGSrcKey,
    EITISrcKey,
    RUSSrcKey,
    AAPGSrcKey,
    CIASrcKey,
)

__all__ = [
    "OGFieldSource",
    "OGFieldSourceView",
    "OGFieldSourceValueView",
    "OGFieldResource",
    "OGFieldResourceView",
    "OGFieldView",
    "LLMSource",
    "LLMSourceView",
    "RMISource",
    "RMISourceView",
    "WoodMacSource",
    "WoodMacSourceView",
    "GemSource",
    "GemSourceView",
    "CCRSource",
    "CCRSourceView",
    "ALBSource",
    "ALBSourceView",
    "BCSource",
    "BCSourceView",
    "NORSource",
    "NORSourceView",
    "TXSource",
    "TXSourceView",
    "LASource",
    "LASourceView",
    "WYSource",
    "WYSourceView",
    "COSource",
    "COSourceView",
    "NDSource",
    "NDSourceView",
    "NMSource",
    "NMSourceView",
    "CASource",
    "CASourceView",
    "AKSource",
    "AKSourceView",
    "BRASource",
    "BRASourceView",
    "PASource",
    "PASourceView",
    "OHSource",
    "OHSourceView",
    "UTSource",
    "UTSourceView",
    "OKSource",
    "OKSourceView",
    "WVSource",
    "WVSourceView",
    "IRQSource",
    "IRQSourceView",
    "NGASource",
    "NGASourceView",
    "BOEMSource",
    "BOEMSourceView",
    "MEXSource",
    "MEXSourceView",
    "SKSource",
    "SKSourceView",
    "KAZSource",
    "KAZSourceView",
    "MBSource",
    "MBSourceView",
    "USGSSource",
    "USGSSourceView",
    "MTSource",
    "MTSourceView",
    "NATCSource",
    "NATCSourceView",
    "EIASource",
    "EIASourceView",
    "MISource",
    "MISourceView",
    "KSSource",
    "KSSourceView",
    "NYSource",
    "NYSourceView",
    "FLSource",
    "FLSourceView",
    "ONTSource",
    "ONTSourceView",
    "COLSource",
    "COLSourceView",
    "GBRSource",
    "GBRSourceView",
    "AUSSource",
    "AUSSourceView",
    "ITASource",
    "ITASourceView",
    "ARGSource",
    "ARGSourceView",
    "EITISource",
    "EITISourceView",
    "RUSSource",
    "RUSSourceView",
    "AAPGSource",
    "AAPGSourceView",
    "CIASource",
    "CIASourceView",
    "SourceRecord",
    "LocationType",
    "OGFieldName",
    "OilGasOwner",
    "OilGasOperator",
    "OGSISrcKey",
    "SOURCE_PRIORITY",
]


LLM_SRC: Final[LLMSrcKey] = "llm"
GEM_SRC: Final[GEMSrcKey] = "gem"
RMI_SRC: Final[RMISrcKey] = "rmi"
WM_SRC: Final[WMSrcKey] = "wm"
CCR_SRC: Final[CCRSrcKey] = "ccr"
ALB_SRC: Final[ALBSrcKey] = "alb"
BC_SRC: Final[BCSrcKey] = "bc"
NOR_SRC: Final[NORSrcKey] = "nor"
TX_SRC: Final[TXSrcKey] = "tx"
LA_SRC: Final[LASrcKey] = "la"
WY_SRC: Final[WYSrcKey] = "wy"
CO_SRC: Final[COSrcKey] = "co"
ND_SRC: Final[NDSrcKey] = "nd"
NM_SRC: Final[NMSrcKey] = "nm"
CA_SRC: Final[CASrcKey] = "ca"
AK_SRC: Final[AKSrcKey] = "ak"
BRA_SRC: Final[BRASrcKey] = "bra"
PA_SRC: Final[PASrcKey] = "pa"
OH_SRC: Final[OHSrcKey] = "oh"
UT_SRC: Final[UTSrcKey] = "ut"
OK_SRC: Final[OKSrcKey] = "ok"
WV_SRC: Final[WVSrcKey] = "wv"
IRQ_SRC: Final[IRQSrcKey] = "irq"
NGA_SRC: Final[NGASrcKey] = "nga"
BOEM_SRC: Final[BOEMSrcKey] = "boem"
MEX_SRC: Final[MEXSrcKey] = "mex"
SK_SRC: Final[SKSrcKey] = "sk"
KAZ_SRC: Final[KAZSrcKey] = "kaz"
MB_SRC: Final[MBSrcKey] = "mb"
USGS_SRC: Final[USGSSrcKey] = "usgs"
MT_SRC: Final[MTSrcKey] = "mt"
NATC_SRC: Final[NATCSrcKey] = "natc"
EIA_SRC: Final[EIASrcKey] = "eia"
MI_SRC: Final[MISrcKey] = "mi"
KS_SRC: Final[KSSrcKey] = "ks"
NY_SRC: Final[NYSrcKey] = "ny"
FL_SRC: Final[FLSrcKey] = "fl"
ONT_SRC: Final[ONTSrcKey] = "ont"
COL_SRC: Final[COLSrcKey] = "col"
GBR_SRC: Final[GBRSrcKey] = "gbr"
AUS_SRC: Final[AUSSrcKey] = "aus"
ITA_SRC: Final[ITASrcKey] = "ita"
ARG_SRC: Final[ARGSrcKey] = "arg"
EITI_SRC: Final[EITISrcKey] = "eiti"
RUS_SRC: Final[RUSSrcKey] = "rus"
AAPG_SRC: Final[AAPGSrcKey] = "aapg"
CIA_SRC: Final[CIASrcKey] = "cia"

# Canonical source coalescing priority (highest first). Single source of truth
# for the coalescer, the query-param default, and the DB seed.
SOURCE_PRIORITY: Final[tuple[OGSISrcKey, ...]] = (
    RMI_SRC,
    WM_SRC,
    CCR_SRC,
    BC_SRC,
    ALB_SRC,
    SK_SRC,
    MB_SRC,
    ONT_SRC,
    NOR_SRC,
    TX_SRC,
    LA_SRC,
    WY_SRC,
    CO_SRC,
    ND_SRC,
    NM_SRC,
    CA_SRC,
    AK_SRC,
    PA_SRC,
    OH_SRC,
    UT_SRC,
    OK_SRC,
    WV_SRC,
    MT_SRC,
    MI_SRC,
    KS_SRC,
    NY_SRC,
    FL_SRC,
    BOEM_SRC,
    BRA_SRC,
    MEX_SRC,
    KAZ_SRC,
    IRQ_SRC,
    NGA_SRC,
    COL_SRC,
    GBR_SRC,
    AUS_SRC,
    ITA_SRC,
    ARG_SRC,
    EITI_SRC,
    RUS_SRC,
    USGS_SRC,
    NATC_SRC,
    EIA_SRC,
    GEM_SRC,
    AAPG_SRC,
    CIA_SRC,
    LLM_SRC,
)


class GemSource(Source[int, GEMSrcKey], OilGasFieldBase):
    source: GEMSrcKey = GEM_SRC


class GemSourceView(SourceView[int, GEMSrcKey], OilGasFieldBase):
    source: GEMSrcKey = GEM_SRC


class CCRSource(Source[int, CCRSrcKey], OilGasFieldBase):
    source: CCRSrcKey = CCR_SRC


class CCRSourceView(SourceView[int, CCRSrcKey], OilGasFieldBase):
    source: CCRSrcKey = CCR_SRC


class ALBSource(Source[int, ALBSrcKey], OilGasFieldBase):
    source: ALBSrcKey = ALB_SRC


class ALBSourceView(SourceView[int, ALBSrcKey], OilGasFieldBase):
    source: ALBSrcKey = ALB_SRC


class BCSource(Source[int, BCSrcKey], OilGasFieldBase):
    source: BCSrcKey = BC_SRC


class BCSourceView(SourceView[int, BCSrcKey], OilGasFieldBase):
    source: BCSrcKey = BC_SRC


class NORSource(Source[int, NORSrcKey], OilGasFieldBase):
    source: NORSrcKey = NOR_SRC


class NORSourceView(SourceView[int, NORSrcKey], OilGasFieldBase):
    source: NORSrcKey = NOR_SRC


class TXSource(Source[int, TXSrcKey], OilGasFieldBase):
    source: TXSrcKey = TX_SRC


class TXSourceView(SourceView[int, TXSrcKey], OilGasFieldBase):
    source: TXSrcKey = TX_SRC


class LASource(Source[int, LASrcKey], OilGasFieldBase):
    source: LASrcKey = LA_SRC


class LASourceView(SourceView[int, LASrcKey], OilGasFieldBase):
    source: LASrcKey = LA_SRC


class WYSource(Source[int, WYSrcKey], OilGasFieldBase):
    source: WYSrcKey = WY_SRC


class WYSourceView(SourceView[int, WYSrcKey], OilGasFieldBase):
    source: WYSrcKey = WY_SRC


class COSource(Source[int, COSrcKey], OilGasFieldBase):
    source: COSrcKey = CO_SRC


class COSourceView(SourceView[int, COSrcKey], OilGasFieldBase):
    source: COSrcKey = CO_SRC


class NDSource(Source[int, NDSrcKey], OilGasFieldBase):
    source: NDSrcKey = ND_SRC


class NDSourceView(SourceView[int, NDSrcKey], OilGasFieldBase):
    source: NDSrcKey = ND_SRC


class NMSource(Source[int, NMSrcKey], OilGasFieldBase):
    source: NMSrcKey = NM_SRC


class NMSourceView(SourceView[int, NMSrcKey], OilGasFieldBase):
    source: NMSrcKey = NM_SRC


class CASource(Source[int, CASrcKey], OilGasFieldBase):
    source: CASrcKey = CA_SRC


class CASourceView(SourceView[int, CASrcKey], OilGasFieldBase):
    source: CASrcKey = CA_SRC


class AKSource(Source[int, AKSrcKey], OilGasFieldBase):
    source: AKSrcKey = AK_SRC


class AKSourceView(SourceView[int, AKSrcKey], OilGasFieldBase):
    source: AKSrcKey = AK_SRC


class BRASource(Source[int, BRASrcKey], OilGasFieldBase):
    source: BRASrcKey = BRA_SRC


class BRASourceView(SourceView[int, BRASrcKey], OilGasFieldBase):
    source: BRASrcKey = BRA_SRC


class PASource(Source[int, PASrcKey], OilGasFieldBase):
    source: PASrcKey = PA_SRC


class PASourceView(SourceView[int, PASrcKey], OilGasFieldBase):
    source: PASrcKey = PA_SRC


class OHSource(Source[int, OHSrcKey], OilGasFieldBase):
    source: OHSrcKey = OH_SRC


class OHSourceView(SourceView[int, OHSrcKey], OilGasFieldBase):
    source: OHSrcKey = OH_SRC


class UTSource(Source[int, UTSrcKey], OilGasFieldBase):
    source: UTSrcKey = UT_SRC


class UTSourceView(SourceView[int, UTSrcKey], OilGasFieldBase):
    source: UTSrcKey = UT_SRC


class OKSource(Source[int, OKSrcKey], OilGasFieldBase):
    source: OKSrcKey = OK_SRC


class OKSourceView(SourceView[int, OKSrcKey], OilGasFieldBase):
    source: OKSrcKey = OK_SRC


class WVSource(Source[int, WVSrcKey], OilGasFieldBase):
    source: WVSrcKey = WV_SRC


class WVSourceView(SourceView[int, WVSrcKey], OilGasFieldBase):
    source: WVSrcKey = WV_SRC


class IRQSource(Source[int, IRQSrcKey], OilGasFieldBase):
    source: IRQSrcKey = IRQ_SRC


class IRQSourceView(SourceView[int, IRQSrcKey], OilGasFieldBase):
    source: IRQSrcKey = IRQ_SRC


class NGASource(Source[int, NGASrcKey], OilGasFieldBase):
    source: NGASrcKey = NGA_SRC


class NGASourceView(SourceView[int, NGASrcKey], OilGasFieldBase):
    source: NGASrcKey = NGA_SRC


class BOEMSource(Source[int, BOEMSrcKey], OilGasFieldBase):
    source: BOEMSrcKey = BOEM_SRC


class BOEMSourceView(SourceView[int, BOEMSrcKey], OilGasFieldBase):
    source: BOEMSrcKey = BOEM_SRC


class MEXSource(Source[int, MEXSrcKey], OilGasFieldBase):
    source: MEXSrcKey = MEX_SRC


class MEXSourceView(SourceView[int, MEXSrcKey], OilGasFieldBase):
    source: MEXSrcKey = MEX_SRC


class SKSource(Source[int, SKSrcKey], OilGasFieldBase):
    source: SKSrcKey = SK_SRC


class SKSourceView(SourceView[int, SKSrcKey], OilGasFieldBase):
    source: SKSrcKey = SK_SRC


class KAZSource(Source[int, KAZSrcKey], OilGasFieldBase):
    source: KAZSrcKey = KAZ_SRC


class KAZSourceView(SourceView[int, KAZSrcKey], OilGasFieldBase):
    source: KAZSrcKey = KAZ_SRC


class MBSource(Source[int, MBSrcKey], OilGasFieldBase):
    source: MBSrcKey = MB_SRC


class MBSourceView(SourceView[int, MBSrcKey], OilGasFieldBase):
    source: MBSrcKey = MB_SRC


class USGSSource(Source[int, USGSSrcKey], OilGasFieldBase):
    source: USGSSrcKey = USGS_SRC


class USGSSourceView(SourceView[int, USGSSrcKey], OilGasFieldBase):
    source: USGSSrcKey = USGS_SRC


class MTSource(Source[int, MTSrcKey], OilGasFieldBase):
    source: MTSrcKey = MT_SRC


class MTSourceView(SourceView[int, MTSrcKey], OilGasFieldBase):
    source: MTSrcKey = MT_SRC


class NATCSource(Source[int, NATCSrcKey], OilGasFieldBase):
    source: NATCSrcKey = NATC_SRC


class NATCSourceView(SourceView[int, NATCSrcKey], OilGasFieldBase):
    source: NATCSrcKey = NATC_SRC


class EIASource(Source[int, EIASrcKey], OilGasFieldBase):
    source: EIASrcKey = EIA_SRC


class EIASourceView(SourceView[int, EIASrcKey], OilGasFieldBase):
    source: EIASrcKey = EIA_SRC


class MISource(Source[int, MISrcKey], OilGasFieldBase):
    source: MISrcKey = MI_SRC


class MISourceView(SourceView[int, MISrcKey], OilGasFieldBase):
    source: MISrcKey = MI_SRC


class KSSource(Source[int, KSSrcKey], OilGasFieldBase):
    source: KSSrcKey = KS_SRC


class KSSourceView(SourceView[int, KSSrcKey], OilGasFieldBase):
    source: KSSrcKey = KS_SRC


class NYSource(Source[int, NYSrcKey], OilGasFieldBase):
    source: NYSrcKey = NY_SRC


class NYSourceView(SourceView[int, NYSrcKey], OilGasFieldBase):
    source: NYSrcKey = NY_SRC


class FLSource(Source[int, FLSrcKey], OilGasFieldBase):
    source: FLSrcKey = FL_SRC


class FLSourceView(SourceView[int, FLSrcKey], OilGasFieldBase):
    source: FLSrcKey = FL_SRC


class ONTSource(Source[int, ONTSrcKey], OilGasFieldBase):
    source: ONTSrcKey = ONT_SRC


class ONTSourceView(SourceView[int, ONTSrcKey], OilGasFieldBase):
    source: ONTSrcKey = ONT_SRC


class COLSource(Source[int, COLSrcKey], OilGasFieldBase):
    source: COLSrcKey = COL_SRC


class COLSourceView(SourceView[int, COLSrcKey], OilGasFieldBase):
    source: COLSrcKey = COL_SRC


class GBRSource(Source[int, GBRSrcKey], OilGasFieldBase):
    source: GBRSrcKey = GBR_SRC


class GBRSourceView(SourceView[int, GBRSrcKey], OilGasFieldBase):
    source: GBRSrcKey = GBR_SRC


class AUSSource(Source[int, AUSSrcKey], OilGasFieldBase):
    source: AUSSrcKey = AUS_SRC


class AUSSourceView(SourceView[int, AUSSrcKey], OilGasFieldBase):
    source: AUSSrcKey = AUS_SRC


class ITASource(Source[int, ITASrcKey], OilGasFieldBase):
    source: ITASrcKey = ITA_SRC


class ITASourceView(SourceView[int, ITASrcKey], OilGasFieldBase):
    source: ITASrcKey = ITA_SRC


class ARGSource(Source[int, ARGSrcKey], OilGasFieldBase):
    source: ARGSrcKey = ARG_SRC


class ARGSourceView(SourceView[int, ARGSrcKey], OilGasFieldBase):
    source: ARGSrcKey = ARG_SRC


class EITISource(Source[int, EITISrcKey], OilGasFieldBase):
    source: EITISrcKey = EITI_SRC


class EITISourceView(SourceView[int, EITISrcKey], OilGasFieldBase):
    source: EITISrcKey = EITI_SRC


class RUSSource(Source[int, RUSSrcKey], OilGasFieldBase):
    source: RUSSrcKey = RUS_SRC


class RUSSourceView(SourceView[int, RUSSrcKey], OilGasFieldBase):
    source: RUSSrcKey = RUS_SRC


class AAPGSource(Source[int, AAPGSrcKey], OilGasFieldBase):
    source: AAPGSrcKey = AAPG_SRC


class AAPGSourceView(SourceView[int, AAPGSrcKey], OilGasFieldBase):
    source: AAPGSrcKey = AAPG_SRC


class CIASource(Source[int, CIASrcKey], OilGasFieldBase):
    source: CIASrcKey = CIA_SRC


class CIASourceView(SourceView[int, CIASrcKey], OilGasFieldBase):
    source: CIASrcKey = CIA_SRC


class WoodMacSource(Source[int, WMSrcKey], OilGasFieldBase):
    source: WMSrcKey = WM_SRC


class WoodMacSourceView(SourceView[int, WMSrcKey], OilGasFieldBase):
    source: WMSrcKey = WM_SRC


class RMISource(Source[int, RMISrcKey], OilGasFieldBase):
    source: RMISrcKey = RMI_SRC


class RMISourceView(SourceView[int, RMISrcKey], OilGasFieldBase):
    source: RMISrcKey = RMI_SRC


class LLMSource(Source[int, LLMSrcKey], OilGasFieldBase):
    source: LLMSrcKey = LLM_SRC


class LLMSourceView(SourceView[int, LLMSrcKey], OilGasFieldBase):
    source: LLMSrcKey = LLM_SRC


OGFieldSource = Annotated[
    GemSource
    | WoodMacSource
    | RMISource
    | LLMSource
    | CCRSource
    | ALBSource
    | BCSource
    | NORSource
    | TXSource
    | LASource
    | WYSource
    | COSource
    | NDSource
    | NMSource
    | CASource
    | AKSource
    | BRASource
    | PASource
    | OHSource
    | UTSource
    | OKSource
    | WVSource
    | IRQSource
    | NGASource
    | BOEMSource
    | MEXSource
    | SKSource
    | KAZSource
    | MBSource
    | USGSSource
    | MTSource
    | NATCSource
    | EIASource
    | MISource
    | KSSource
    | NYSource
    | FLSource
    | ONTSource
    | COLSource
    | GBRSource
    | AUSSource
    | ITASource
    | ARGSource
    | EITISource
    | RUSSource
    | AAPGSource
    | CIASource,
    Field(discriminator="source"),
]

OGFieldSourceView = Annotated[
    GemSourceView
    | WoodMacSourceView
    | RMISourceView
    | LLMSourceView
    | CCRSourceView
    | ALBSourceView
    | BCSourceView
    | NORSourceView
    | TXSourceView
    | LASourceView
    | WYSourceView
    | COSourceView
    | NDSourceView
    | NMSourceView
    | CASourceView
    | AKSourceView
    | BRASourceView
    | PASourceView
    | OHSourceView
    | UTSourceView
    | OKSourceView
    | WVSourceView
    | IRQSourceView
    | NGASourceView
    | BOEMSourceView
    | MEXSourceView
    | SKSourceView
    | KAZSourceView
    | MBSourceView
    | USGSSourceView
    | MTSourceView
    | NATCSourceView
    | EIASourceView
    | MISourceView
    | KSSourceView
    | NYSourceView
    | FLSourceView
    | ONTSourceView
    | COLSourceView
    | GBRSourceView
    | AUSSourceView
    | ITASourceView
    | ARGSourceView
    | EITISourceView
    | RUSSourceView
    | AAPGSourceView
    | CIASourceView,
    Field(discriminator="source"),
]

OG_FIELD_SOURCE_VIEW_ADAPTER = TypeAdapter(OGFieldSourceView)


class OGFieldView(OilGasFieldBase):
    id: int
    # STIT-418: when a request for a merged-away resource is redirected to the
    # resource it was merged into, this holds the id the caller originally asked
    # for. ``None`` when the caller received exactly the resource it requested.
    requested_resource_id: int | None = None


class OGFieldListItemView(BaseModel):
    id: int
    data: OilGasFieldBase
    provenance: dict[str, OGSISrcKey | None] = Field(default_factory=dict)


class OGFieldListItemWithSourcesView(OGFieldListItemView):
    # Every source attached to the field that the caller may read, including
    # sources that win none of its values (so are absent from ``provenance``).
    sources: list[OGSISrcKey]


class OGFieldDetailView(OGFieldListItemView):
    source_data: list[OGFieldSourceView] = Field(default_factory=list)
    # STIT-418: see ``OGFieldView.requested_resource_id``. Set when the detail
    # endpoint redirected a merged-away resource to its terminal resource.
    requested_resource_id: int | None = None

    @field_validator("source_data", mode="before")
    @classmethod
    def _normalize_source_data(cls, value):
        if not isinstance(value, list):
            return value
        normalized = []
        for item in value:
            normalized.append(OG_FIELD_SOURCE_VIEW_ADAPTER.validate_python(item))
        return normalized


class OGFieldSourceValueView(BaseModel):
    """One source's value for a single field, in effective priority order.

    Returned by the per-field source-values endpoint, winner-first. ``source_id``
    is the id of the source record (distinct from any resource id). ``priority``
    is the row's 0-based rank in that order (0 = coalesced winner); it is a rank
    *position*, not the stored priority number, because per-field tiering means
    the raw numbers are no longer a single cross-record total order. **Consumers
    rely on list order**, which is authoritative. ``is_override`` marks a row a
    curator has explicitly re-ranked for this field (tier 0); non-override rows
    (tier 1) fall back to the global default priority and rank below every
    curated row.
    """

    source: OGSISrcKey
    source_id: int
    value: Any
    priority: int
    is_override: bool = False


class OGFieldResource(Resource[int, OGFieldSource]):
    provenance: dict[str, tuple[Any, OGSISrcKey, int] | None] = Field(
        default_factory=dict
    )
    view: OilGasFieldBase | None = None


class OGFieldResourceView(Resource[int, OGFieldSourceView]):
    provenance: dict[str, tuple[Any, OGSISrcKey, int] | None] = Field(
        default_factory=dict
    )
    view: OilGasFieldBase | None = None
