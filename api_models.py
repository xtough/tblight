"""Pydantic response models for the Tourenbuch light HTTP API.

Defines the single source of truth for OpenAPI response schemas emitted by
``app.py`` and consumed by frontend TypeScript code generation.
"""

from typing import Annotated, Generic, Literal, Optional, TypeVar, Union

from pydantic import BaseModel, Field

T = TypeVar("T")

OwnerRole = Literal["lead", "follow", "attempt", "other"]
WegeTreeLevel = Literal[
    "land", "region", "gebiet", "gebiet_children", "gruppe_gipfel", "wege"
]
BegehungenTreeLevel = Literal["year", "month", "day"]
BackupFormat = Literal["zip", "sqlite"]
FlagChar = Literal["F", "T"]
MslStatus = Literal["unavailable", "absent", "single", "conflict"]
SummitMapStatus = Literal["led", "follow", "attempt", "unclimbed", "climbed"]


# ── Pagination & Generic Helpers ─────────────────────────────────────────────


class PageResponse(BaseModel, Generic[T]):
    total: int
    page: int
    page_size: int
    items: list[T]


class DeleteResult(BaseModel):
    deleted: dict[str, int]


class ReorderResult(BaseModel):
    entity: Literal["regionen", "gebiete", "gipfel", "wege", "begehungen", "seilschaft"]
    ordered_ids: list[int]
    parent_id: Optional[int] = None
    gruppe_id: Optional[int] = None
    datum: Optional[str] = None


# ── Owner & Static Lookups ───────────────────────────────────────────────────


class OwnerPerson(BaseModel):
    ID: int
    NAME: Optional[str]
    VORNAME: Optional[str]
    SPITZNAME: Optional[str]


class OwnerResponse(BaseModel):
    owner: Optional[OwnerPerson]


class Nutzer(BaseModel):
    ID: int
    PERSON: int
    NAME: Optional[str]
    VORNAME: Optional[str]
    SPITZNAME: Optional[str]
    IS_OWNER: bool


class Land(BaseModel):
    ID: int
    LAND: str
    NKZ: Optional[str]


class LandRegionItem(BaseModel):
    ID: int
    REGION: str
    NAME2: Optional[str]
    N_GEBIETE: int
    N_WEGE: int


class LandDetail(BaseModel):
    ID: int
    TYPISCH: Optional[str] = None
    LAND: str
    NKZ: Optional[str]
    N_REGIONEN: int
    N_GEBIETE: int
    N_GIPFEL: int
    N_WEGE: int
    N_BEGEHUNGEN: int
    regionen: list[LandRegionItem]


class Region(BaseModel):
    ID: int
    REGION: str
    NAME2: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]


class RegionGebietItem(BaseModel):
    ID: int
    GEBIET: str
    NAME2: Optional[str]
    N_GIPFEL: int
    N_WEGE: int


class RegionDetail(BaseModel):
    ID: int
    POSNR: Optional[int] = None
    B: Optional[str] = None
    REGION: str
    NAME2: Optional[str]
    NOTIZ: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]
    N_GEBIETE: int
    N_GIPFEL: int
    N_WEGE: int
    N_BEGEHUNGEN: int
    gebiete: list[RegionGebietItem]


class Gebiet(BaseModel):
    ID: int
    GEBIET: str
    NAME2: Optional[str]
    REGION_ID: Optional[int]
    NOTIZ: Optional[str]
    REGION: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]
    GESTEIN: Optional[str]
    N_GIPFEL: int
    N_WEGE: int


class ChildGipfelItem(BaseModel):
    ID: int
    GIPFEL: str
    NAME2: Optional[str]
    GIPFELTYP: Optional[str]
    N_WEGE: int
    N_BEGEHUNGEN: int


class WegeTreeGruppeItem(BaseModel):
    ID: int
    GRUPPE: str
    N_GIPFEL: int
    N_WEGE: int


class GebietDetail(BaseModel):
    ID: int
    POSNR: Optional[int] = None
    X: Optional[str] = None
    Q: Optional[int] = None
    B: Optional[str] = None
    GESTEIN_ID: Optional[int] = None
    SKALA_ID: Optional[int] = None
    GEBIET: str
    NAME2: Optional[str]
    NOTIZ: Optional[str]
    REGION_ID: Optional[int]
    REGION: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]
    GESTEIN: Optional[str]
    SKALA: Optional[str]
    SKALA_AKZ: Optional[str]
    N_GRUPPEN: int
    N_GIPFEL: int
    N_WEGE: int
    N_BEGEHUNGEN: int
    gruppen: list[WegeTreeGruppeItem]
    gipfel: list[ChildGipfelItem]


class GruppeDetail(BaseModel):
    ID: int
    QGR: Optional[int] = None
    KINDFGR: Optional[int] = None
    KINDFGR_HINT: Optional[str] = None
    B: Optional[str] = None
    GRUPPE: str
    NOTIZ: Optional[str]
    GEBIET_ID: Optional[int]
    GEBIET: Optional[str]
    REGION_ID: Optional[int]
    REGION: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]
    N_GIPFEL: int
    N_WEGE: int
    N_BEGEHUNGEN: int
    gipfel: list[ChildGipfelItem]


class Grade(BaseModel):
    GRDX: int
    GRD: Optional[str]
    GRDR: Optional[str]


class GradeUiaaLookup(BaseModel):
    GRDXUIAA: int
    GRDUIAA: Optional[str]


class Person(BaseModel):
    ID: int
    NAME: Optional[str]
    VORNAME: Optional[str]
    SPITZNAME: Optional[str]
    N_BEGEHUNGEN: int
    LAST_DATUM: Optional[str]
    IS_OWNER: bool
    IS_SEILPARTNER: bool
    IS_NUTZER: bool


class PersonTopArea(BaseModel):
    GEBIET_ID: int
    GEBIET: str
    N_BEGEHUNGEN: int


class PersonSummary(BaseModel):
    N_BEGEHUNGEN: int
    N_LEAD: int
    N_FOLLOW: int
    N_ATTEMPTS: int
    ERSTE: Optional[str]
    LETZTE: Optional[str]
    MAX_GRDX: Optional[int]
    MAX_GRAD_TEXT: Optional[str]
    top_areas: list[PersonTopArea]


class PersonBegehung(BaseModel):
    ID: int
    DATUM: Optional[str]
    WEG_ID: int
    WEG: Optional[str]
    GRDX: Optional[int]
    GRAD_TEXT: Optional[str]
    GIPFEL_ID: int
    GIPFEL: Optional[str]
    GEBIET_ID: Optional[int]
    GEBIET: Optional[str]
    ART: Optional[str]
    STIL: Optional[str]
    VERSUCH: bool
    OWNER_ROLE: OwnerRole
    NOTIZ: Optional[str]


class PersonDetail(BaseModel):
    ID: int
    NAME: Optional[str]
    VORNAME: Optional[str]
    SPITZNAME: Optional[str]
    GEB: Optional[str]
    GEST: Optional[str]
    NOTIZ: Optional[str]
    PRIOR: Optional[int]
    IS_OWNER: bool
    IS_SEILPARTNER: bool
    IS_NUTZER: bool
    summary: PersonSummary
    begehungen: list[PersonBegehung]


class BegartLookup(BaseModel):
    ID: int
    ART: Optional[str]
    TEXT: Optional[str]
    V: Optional[str]


class BegstilLookup(BaseModel):
    ID: int
    STIL: Optional[str]
    TEXT: Optional[str]
    BEWERTUNG: Optional[int]
    ORIGINAL: Optional[str]


class GipfeltypLookup(BaseModel):
    ID: int
    TYP: Optional[str]
    INFO: Optional[str]
    GIF: Optional[str]


class WegetypLookup(BaseModel):
    ID: int
    WEGTYP: Optional[str]


# ── Gipfel ───────────────────────────────────────────────────────────────────


class GesteinLookup(BaseModel):
    ID: int
    GESTEIN: Optional[str]


class SkalaLookup(BaseModel):
    ID: int
    SKALA: Optional[str]
    AKZ: Optional[str]


class QualityLookup(BaseModel):
    ID: int
    Q: Optional[str]
    G_HINT: Optional[str]
    W_HINT: Optional[str]
    K_HINT: Optional[str]


class SiLookup(BaseModel):
    ID: int
    AKZ: Optional[str]
    TEXT: Optional[str]


class GrdsprungLookup(BaseModel):
    ID: int
    GRDSP: Optional[int]
    TEXT: Optional[str]


class AusrichtungLookup(BaseModel):
    ID: int
    HR: Optional[str]
    HRTEXT: Optional[str]
    AUSRICHTUNG: Optional[str]


class StatusLookup(BaseModel):
    ID: int
    STATUS: Optional[str]


class WertungHeiniLookup(BaseModel):
    ID: int
    WHEINI: Optional[str]
    AZ: Optional[str]


class WertungKkfLookup(BaseModel):
    ID: int
    WKKF: Optional[str]
    AZ: Optional[str]
    WERTUNG: Optional[int]
    K: Optional[str]


class AnforderungLookup(BaseModel):
    ID: int
    ANFORDERUNG: Optional[str]


class CharakterLookup(BaseModel):
    ID: int
    CHARAKTER: Optional[str]
    CGRUPPE: Optional[str]
    POSNR: Optional[int]


class EignungLookup(BaseModel):
    ID: int
    EIGNUNG: Optional[str]


class InfoLookup(BaseModel):
    ID: int
    INFO: Optional[str]


class LageLookup(BaseModel):
    ID: int
    LAGE: Optional[str]


class NeigungLookup(BaseModel):
    ID: int
    NEIGUNG: Optional[str]


class SicherungLookup(BaseModel):
    ID: int
    SIART: Optional[str]
    INSS: Optional[str]


class GruppeLookup(BaseModel):
    ID: int
    GRUPPE: str
    GEBIET_ID: int


class GipfelListItem(BaseModel):
    ID: int
    GIPFEL: str
    NAME2: Optional[str]
    H: Optional[int]
    GPS_B: Optional[float]
    GPS_L: Optional[float]
    GEBIET: Optional[str]
    GEBIET_ID: Optional[int]
    GIPFELTYP: Optional[str]
    N_WEGE: int
    N_BEGEHUNGEN: int


class SummitMapItem(BaseModel):
    ID: int
    GIPFEL: str
    NAME2: Optional[str] = None
    GPS_B: float
    GPS_L: float
    H: Optional[int] = None
    GIPFELTYP: Optional[str] = None
    GRUPPE_ID: Optional[int] = None
    GRUPPE: Optional[str] = None
    GEBIET_ID: Optional[int] = None
    GEBIET: Optional[str] = None
    REGION_ID: Optional[int] = None
    REGION: Optional[str] = None
    LAND_ID: Optional[int] = None
    LAND: Optional[str] = None
    N_WEGE: int
    N_BEGEHUNGEN: int
    STATUS: SummitMapStatus


class UnpositionedSummitItem(BaseModel):
    ID: int
    GIPFEL: str
    NAME2: Optional[str] = None
    GEBIET_ID: Optional[int] = None
    GEBIET: Optional[str] = None
    STATUS: SummitMapStatus


class SummitMapResponse(BaseModel):
    total: int
    positioned: int
    unpositioned: int
    items: list[SummitMapItem]
    unpositioned_items: list[UnpositionedSummitItem]


class GipfelWeg(BaseModel):
    ID: int
    WEG: str
    NAME2: Optional[str]
    GRDX: Optional[int]
    GRAD_TEXT: Optional[str]
    GRDXOU: Optional[int]
    GRDXRP: Optional[int]
    GRDSP: Optional[int] = None
    GRDSP_TEXT: Optional[str] = None
    GRDO: Optional[str] = None
    STATUS: Optional[int] = None
    STATUS_TEXT: Optional[str] = None
    TYP: Optional[int] = None
    TYP_TEXT: Optional[str] = None
    MSL_COUNT: Optional[int] = None
    MSL_NSL: Optional[int] = None
    MSL_L: Optional[int] = None
    QW: Optional[int]
    NOTIZ: Optional[str]
    CRUX: Optional[str]
    TIPP: Optional[str]
    N_BEGEHUNGEN: int


class GipfelDetail(BaseModel):
    ID: int
    POSNR: Optional[int] = None
    OWNER_GIPFEL_NR: Optional[int] = None
    OWNER_N_BEGEHUNGEN: Optional[int] = None
    KINDF: Optional[int] = None
    KINDF_HINT: Optional[str] = None
    STATUS: Optional[int] = None
    STATUS_TEXT: Optional[str] = None
    SPERRDATAB: Optional[int] = None
    SPERRDATBIS: Optional[int] = None
    GIP_GUID: Optional[str] = None
    GEBIET_ID: Optional[int]
    GRUPPE_ID: Optional[int] = None
    GIPFEL: str
    NAME2: Optional[str] = None
    QG: Optional[int] = None
    NOTIZ: Optional[str]
    TYP: Optional[int] = None
    H: Optional[int]
    GPS_B: Optional[float] = None
    GPS_L: Optional[float] = None
    B: Optional[str] = None
    X: Optional[str] = None
    PRIVAT: Optional[str] = None
    INDATE: Optional[str] = None
    LASTUPDATE: Optional[str] = None
    GRUPPE: Optional[str]
    GEBIET: Optional[str]
    REGION_ID: Optional[int]
    REGION: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]
    GIPFELTYP: Optional[str]
    wege: list[GipfelWeg]


# ── Wege & Hierarchy Tree ────────────────────────────────────────────────────


class WegListItem(BaseModel):
    ID: int
    WEG: Optional[str]
    NAME2: Optional[str]
    GRDX: Optional[int]
    GRAD_TEXT: Optional[str]
    GRDXOU: Optional[int]
    GRAD_OU_TEXT: Optional[str]
    GRDXRP: Optional[int]
    GRAD_RP_TEXT: Optional[str]
    GRDSP: Optional[int] = None
    GRDSP_TEXT: Optional[str] = None
    GRDO: Optional[str] = None
    STATUS: Optional[int] = None
    STATUS_TEXT: Optional[str] = None
    TYP: Optional[int] = None
    TYP_TEXT: Optional[str] = None
    MSL_COUNT: Optional[int] = None
    MSL_NSL: Optional[int] = None
    MSL_L: Optional[int] = None
    QW: Optional[int]
    BESCHREIBUNG: Optional[str]
    CRUX: Optional[str]
    TIPP: Optional[str]
    GIPFEL: Optional[str]
    GIPFEL_ID: int
    GRUPPE_ID: Optional[int]
    GRUPPE: Optional[str]
    GEBIET: Optional[str]
    GEBIET_ID: Optional[int]
    REGION_ID: Optional[int]
    REGION: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]
    N_BEGEHUNGEN: int
    CHARAKTER: Optional[str]
    SICHERUNG: Optional[str]


class WegeTreeLandItem(BaseModel):
    ID: int
    LAND: str
    N_WEGE: int


class WegeTreeRegionItem(BaseModel):
    ID: int
    REGION: str
    N_WEGE: int


class WegeTreeGebietItem(BaseModel):
    ID: int
    GEBIET: str
    N_WEGE: int


class WegeTreeGipfelItem(BaseModel):
    ID: int
    GIPFEL: str
    NAME2: Optional[str]
    N_WEGE: int


class WegeTreeWegItem(BaseModel):
    ID: int
    WEG: Optional[str]
    NAME2: Optional[str]
    GRDX: Optional[int]
    GRAD_TEXT: Optional[str]
    GRDXOU: Optional[int]
    GRAD_OU_TEXT: Optional[str]
    GRDXRP: Optional[int]
    GRAD_RP_TEXT: Optional[str]
    GRDSP: Optional[int] = None
    GRDSP_TEXT: Optional[str] = None
    GRDO: Optional[str] = None
    STATUS: Optional[int] = None
    STATUS_TEXT: Optional[str] = None
    TYP: Optional[int] = None
    TYP_TEXT: Optional[str] = None
    MSL_COUNT: Optional[int] = None
    MSL_NSL: Optional[int] = None
    MSL_L: Optional[int] = None
    QW: Optional[int]
    N_BEGEHUNGEN: int
    CHARAKTER: Optional[str]
    SICHERUNG: Optional[str]


class WegeTreeLandResponse(BaseModel):
    level: Literal["land"]
    items: list[WegeTreeLandItem]


class WegeTreeRegionResponse(BaseModel):
    level: Literal["region"]
    items: list[WegeTreeRegionItem]


class WegeTreeGebietResponse(BaseModel):
    level: Literal["gebiet"]
    items: list[WegeTreeGebietItem]


class WegeTreeGebietChildrenResponse(BaseModel):
    level: Literal["gebiet_children"]
    gruppen: list[WegeTreeGruppeItem]
    gipfel: list[WegeTreeGipfelItem]


class WegeTreeGruppeGipfelResponse(BaseModel):
    level: Literal["gruppe_gipfel"]
    items: list[WegeTreeGipfelItem]


class WegeTreeWegeResponse(BaseModel):
    level: Literal["wege"]
    items: list[WegeTreeWegItem]


WegeTreeResponse = Annotated[
    Union[
        WegeTreeLandResponse,
        WegeTreeRegionResponse,
        WegeTreeGebietResponse,
        WegeTreeGebietChildrenResponse,
        WegeTreeGruppeGipfelResponse,
        WegeTreeWegeResponse,
    ],
    Field(discriminator="level"),
]


class RouteAttributeRef(BaseModel):
    ID: Optional[int] = None
    POSNR: Optional[int] = None


class WegCharakterTag(RouteAttributeRef):
    CHARAKTER: str


class WegSicherungTag(RouteAttributeRef):
    SIART: str


class WegAnforderungTag(RouteAttributeRef):
    ANFORDERUNG: str


class WegNeigungTag(RouteAttributeRef):
    NEIGUNG: str


class WegLageTag(RouteAttributeRef):
    LAGE: str


class WegEignungTag(RouteAttributeRef):
    EIGNUNG: str


class WegInfoTag(RouteAttributeRef):
    INFO: str


class WegVariantRef(BaseModel):
    ID: int
    WEG: Optional[str]
    GRDX: Optional[int] = None
    GRAD_TEXT: Optional[str] = None
    GRDSP: Optional[int] = None
    GRDSP_TEXT: Optional[str] = None
    GRDO: Optional[str] = None


class WegBegehung(BaseModel):
    ID: int
    DATUM: Optional[str]
    NOTIZ: Optional[str]
    PARTNER: Optional[str]
    STIL: Optional[str]
    ART: Optional[str]
    EIGENE: bool


class WegMslRecord(BaseModel):
    ID: Optional[int] = None
    WEG_ID: int
    NSL: Optional[int] = None
    L: Optional[int] = None
    TZ: Optional[str] = None
    TK: Optional[str] = None
    TA: Optional[str] = None
    EINSTUFUNG: Optional[str] = None
    GRDXUIAA: Optional[int] = None
    GRAD_UIAA_TEXT: Optional[str] = None
    GRDXAUIAA: Optional[int] = None
    GRAD_OBL_UIAA_TEXT: Optional[str] = None
    GRDAUIAA: Optional[int] = None
    SICHERUNG: Optional[str] = None
    ABSTIEG: Optional[str] = None
    ZUSTIEG: Optional[str] = None
    EINSTIEG: Optional[str] = None
    APUNKT: Optional[int] = None


class WegMslDetail(BaseModel):
    status: MslStatus
    records: list[WegMslRecord]


class WegDetail(BaseModel):
    ID: int
    POSNR: Optional[int] = None
    WEG_GUID: Optional[str] = None
    GIPFEL_ID: int
    WEG: Optional[str]
    NAME2: Optional[str] = None
    QW: Optional[int]
    SI: Optional[int] = None
    SI_AKZ: Optional[str] = None
    SI_TEXT: Optional[str] = None
    GRDX: Optional[int]
    GRAD_TEXT: Optional[str]
    GRDXOU: Optional[int]
    GRAD_OU_TEXT: Optional[str]
    GRDXRP: Optional[int]
    GRAD_RP_TEXT: Optional[str]
    GRDSP: Optional[int] = None
    GRDSP_TEXT: Optional[str] = None
    GRDO: Optional[str] = None
    SKALA: Optional[str]
    SKALA_AKZ: Optional[str]
    AUSRICHTUNG: Optional[int] = None
    AUSRICHTUNG_HR: Optional[str] = None
    AUSRICHTUNG_TEXT: Optional[str] = None
    STATUS: Optional[int] = None
    STATUS_TEXT: Optional[str] = None
    NR: Optional[int] = None
    EB_TEXT: Optional[str] = None
    EBEG: Optional[int] = None
    KEY_TT: Optional[int] = None
    BESCHREIBUNG: Optional[str]
    CRUX: Optional[str]
    TIPP: Optional[str]
    NOTIZ: Optional[str] = None
    TYP: Optional[int] = None
    TYP_TEXT: Optional[str] = None
    VAR_ZU: Optional[int] = None
    B: Optional[str] = None
    X: Optional[str] = None
    A_HEINI: Optional[str] = None
    W_HEINI: Optional[int] = None
    W_HEINI_TEXT: Optional[str] = None
    GRDX_HEINI: Optional[int] = None
    GRAD_HEINI_TEXT: Optional[str] = None
    GRDXOU_HEINI: Optional[int] = None
    GRAD_OU_HEINI_TEXT: Optional[str] = None
    GRDXRP_HEINI: Optional[int] = None
    GRAD_RP_HEINI_TEXT: Optional[str] = None
    GRDSP_HEINI: Optional[int] = None
    GRDSP_HEINI_TEXT: Optional[str] = None
    A_KKF: Optional[str] = None
    W_KKF: Optional[int] = None
    W_KKF_TEXT: Optional[str] = None
    W_KKF_KLASSIKER: bool = False
    GRDX_KKF: Optional[int] = None
    GRAD_KKF_TEXT: Optional[str] = None
    GRDXOU_KKF: Optional[int] = None
    GRAD_OU_KKF_TEXT: Optional[str] = None
    GRDXRP_KKF: Optional[int] = None
    GRAD_RP_KKF_TEXT: Optional[str] = None
    GRDSP_KKF: Optional[int] = None
    GRDSP_KKF_TEXT: Optional[str] = None
    PRIVAT: Optional[str] = None
    INDATE: Optional[str] = None
    LASTUPDATE: Optional[str] = None
    GIPFEL: Optional[str]
    GPS_B: Optional[float] = None
    GPS_L: Optional[float] = None
    GRUPPE_ID: Optional[int]
    GRUPPE: Optional[str]
    GEBIET_ID: Optional[int]
    GEBIET: Optional[str]
    REGION_ID: Optional[int]
    REGION: Optional[str]
    LAND_ID: Optional[int]
    LAND: Optional[str]
    charakter: list[WegCharakterTag]
    sicherung: list[WegSicherungTag]
    anforderung: list[WegAnforderungTag]
    neigung: list[WegNeigungTag]
    lage: list[WegLageTag]
    eignung: list[WegEignungTag]
    info: list[WegInfoTag]
    parent_weg: Optional[WegVariantRef] = None
    varianten: list[WegVariantRef]
    msl: WegMslDetail
    begehungen: list[WegBegehung]


# ── Begehungen, Temporal Explorer & Tagesnotizen ─────────────────────────────


class RoleSplitCounts(BaseModel):
    N_TOTAL: int
    N_LEAD: int
    N_FOLLOW: int
    N_ATTEMPTS: int
    N_OTHER: int


class BegehungListItem(BaseModel):
    ID: int
    GRDO: Optional[str] = None
    TYP: Optional[int] = None
    TYP_TEXT: Optional[str] = None
    MSL_COUNT: Optional[int] = None
    MSL_NSL: Optional[int] = None
    MSL_L: Optional[int] = None
    DATUM: Optional[str]
    NOTIZ: Optional[str]
    WEG: Optional[str]
    WEG_ID: int
    GRDX: Optional[int]
    GRAD_TEXT: Optional[str]
    GIPFEL: Optional[str]
    GIPFEL_ID: int
    GEBIET: Optional[str]
    GEBIET_ID: Optional[int]
    PARTNER: Optional[str]
    STIL: Optional[str]
    VERSUCH: bool
    EIGENE: bool
    OWNER_ROLE: OwnerRole


class BegehungenTreeYearItem(RoleSplitCounts):
    YEAR: int
    N_TAGE: int
    N_NOTIZEN: int


class BegehungenTreeMonthItem(RoleSplitCounts):
    YEAR: int
    MONTH: int
    N_TAGE: int
    N_NOTIZEN: int


class BegehungenTreeDayItem(RoleSplitCounts):
    DATUM: str
    YEAR: int
    MONTH: int
    DAY: int
    N_NOTIZEN: int
    GEBIETE: Optional[str]


class BegehungenTreeYearResponse(BaseModel):
    level: Literal["year"]
    items: list[BegehungenTreeYearItem]


class BegehungenTreeMonthResponse(BaseModel):
    level: Literal["month"]
    items: list[BegehungenTreeMonthItem]


class BegehungenTreeDayResponse(BaseModel):
    level: Literal["day"]
    items: list[BegehungenTreeDayItem]


BegehungenTreeResponse = Annotated[
    Union[
        BegehungenTreeYearResponse,
        BegehungenTreeMonthResponse,
        BegehungenTreeDayResponse,
    ],
    Field(discriminator="level"),
]


class TemporalSummary(RoleSplitCounts):
    N_TAGE: int
    N_WEGE: int
    N_GIPFEL: int
    N_GEBIETE: int
    N_NOTIZEN: int


class YearHeatmapDay(RoleSplitCounts):
    DATUM: str
    YEAR: int
    MONTH: int
    DAY: int
    N_NOTIZEN: int


class BegehungenYearDetail(BaseModel):
    YEAR: int
    summary: TemporalSummary
    months: list[BegehungenTreeMonthItem]
    days: list[YearHeatmapDay]


class BegehungenMonthDayItem(YearHeatmapDay):
    GEBIETE: Optional[str]
    GIPFEL: Optional[str]


class BegehungenMonthDetail(BaseModel):
    YEAR: int
    MONTH: int
    summary: TemporalSummary
    days: list[BegehungenMonthDayItem]


class Tagesnotiz(BaseModel):
    ID: int
    DATUM: str
    NUTZER: int
    TITEL: Optional[str]
    NOTIZ: Optional[str]
    PRIVAT: FlagChar
    DRUCKEN: FlagChar


class BegehungenDayItem(BegehungListItem):
    POSNR: Optional[int]
    ART: Optional[str]


class BegehungenDayDetail(BaseModel):
    DATUM: str
    YEAR: int
    MONTH: int
    DAY: int
    summary: TemporalSummary
    tagesnotizen: list[Tagesnotiz]
    items: list[BegehungenDayItem]


class SeilschaftMember(BaseModel):
    ID: int
    PERSON_ID: int
    ART_ID: int
    STIL_ID: Optional[int]
    VERSUCH: Optional[str]
    V: Optional[str]
    POSNR: Optional[int]
    GRDXBEG: Optional[int]
    GRAD_BEG_TEXT: Optional[str]
    NAME: Optional[str]
    VORNAME: Optional[str]
    SPITZNAME: Optional[str]
    ART: Optional[str]
    STIL: Optional[str]
    NOTIZ: Optional[str]


class BegehungDetail(BaseModel):
    ID: int
    OWNER_BEG_NR: Optional[int] = None
    OWNER_VORSTIEG_NR: Optional[int] = None
    GEZ: Optional[int] = None
    DU_TEXT: Optional[str] = None
    BEG_GUID: Optional[str] = None
    WEG_ID: int
    DATUM: Optional[str]
    NOTIZ: Optional[str]
    POSNR: Optional[int] = None
    X: Optional[str] = None
    DU: Optional[str] = None
    INDATE: Optional[str] = None
    LASTUPDATE: Optional[str] = None
    WEG: Optional[str]
    GRDX: Optional[int]
    GRAD_TEXT: Optional[str]
    TYP: Optional[int] = None
    TYP_TEXT: Optional[str] = None
    MSL_COUNT: Optional[int] = None
    MSL_NSL: Optional[int] = None
    MSL_L: Optional[int] = None
    GIPFEL: Optional[str]
    GEBIET: Optional[str]
    REGION: Optional[str]
    seilschaft: list[SeilschaftMember]


# ── Statistics ───────────────────────────────────────────────────────────────


class StatsSummary(BaseModel):
    N_BEGEHUNGEN: int
    N_LEAD: int
    N_FOLLOW: int
    N_ATTEMPTS: int
    N_WEGE: int
    N_GIPFEL: int
    N_GEBIETE: int
    ERSTE: Optional[str]
    LETZTE: Optional[str]


class StatsPerYear(BaseModel):
    JAHR: str
    N: int
    N_LEAD: int
    N_FOLLOW: int


class StatsGradeDist(BaseModel):
    GRAD: str
    N: int
    N_LEAD: int
    N_FOLLOW: int


class StatsTopPartner(BaseModel):
    NAME: str
    N: int


class StatsAreaVisited(BaseModel):
    GEBIET: str
    N_BEGEHUNGEN: int
    N_GIPFEL: int


class Stats(BaseModel):
    summary: StatsSummary
    per_year: list[StatsPerYear]
    grade_dist: list[StatsGradeDist]
    top_partners: list[StatsTopPartner]
    areas_visited: list[StatsAreaVisited]


# ── Database Backup & Restore ────────────────────────────────────────────────


class BackupCounts(BaseModel):
    gebiete: int
    gipfel: int
    wege: int
    begehungen: int


class BackupPreviousInfo(BaseModel):
    exists: bool
    filename: str
    size_bytes: Optional[int]
    modified_at: Optional[str]


class BackupStatus(BaseModel):
    exists: bool
    filename: str
    size_bytes: Optional[int]
    modified_at: Optional[str]
    tables: Optional[int]
    counts: Optional[BackupCounts]
    writable_schema: Optional[bool]
    previous: BackupPreviousInfo


class BackupRestoreResult(BaseModel):
    restored: bool
    input_format: BackupFormat
    previous_backup_created: bool
    previous_backup_filename: Optional[str]
    tables: int
    counts: BackupCounts
    manifest_verified: bool


# ── Catalog Packages (Additive Import) ───────────────────────────────────────

CatalogImportMode = Literal["add-only", "fill-missing", "update-metadata"]
CatalogPackageProfile = Literal["public", "share"]
CatalogInputFormat = Literal["json", "zip"]


class CatalogPackageCounts(BaseModel):
    countries: int
    regions: int
    areas: int
    summit_groups: int
    summits: int
    routes: int
    msl: int


class CatalogPackageMetadata(BaseModel):
    format_version: int
    profile: CatalogPackageProfile
    input_format: CatalogInputFormat
    created_at: Optional[str]
    source: Optional[str]
    attribution: Optional[str]
    counts: CatalogPackageCounts


class CatalogEntityDiff(BaseModel):
    added: int
    updated: int
    skipped: int


class CatalogEntityCounts(BaseModel):
    countries: CatalogEntityDiff
    regions: CatalogEntityDiff
    areas: CatalogEntityDiff
    summit_groups: CatalogEntityDiff
    summits: CatalogEntityDiff
    routes: CatalogEntityDiff
    msl: CatalogEntityDiff


class CatalogNewLookups(BaseModel):
    countries: int
    scales: int
    rock_types: int


class CatalogImportPreview(BaseModel):
    mode: CatalogImportMode
    package: CatalogPackageMetadata
    entities: CatalogEntityCounts
    new_lookups: CatalogNewLookups
    warnings: list[str]


class CatalogImportResult(BaseModel):
    imported: bool
    mode: CatalogImportMode
    package: CatalogPackageMetadata
    entities: CatalogEntityCounts
    new_lookups: CatalogNewLookups
    warnings: list[str]
    previous_backup_created: bool
    previous_backup_filename: Optional[str]
