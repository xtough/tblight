// Hand-written API contract for the fields the views use.
// End-to-end generated types are tracked in issue #10.

export interface Page<T> {
  total: number
  page: number
  page_size: number
  items: T[]
}

export interface PageParams {
  page?: number
  page_size?: number
}

export interface Land {
  ID: number
  LAND: string
  NKZ: string | null
}

export interface LandRegionItem {
  ID: number
  REGION: string
  NAME2: string | null
  N_GEBIETE: number
  N_WEGE: number
}

export interface LandDetail {
  ID: number
  LAND: string
  NKZ: string | null
  N_REGIONEN: number
  N_GEBIETE: number
  N_GIPFEL: number
  N_WEGE: number
  N_BEGEHUNGEN: number
  regionen: LandRegionItem[]
}

export interface Region {
  ID: number
  REGION: string
  NAME2: string | null
  LAND_ID?: number | null
  LAND: string | null
}

export interface RegionGebietItem {
  ID: number
  GEBIET: string
  NAME2: string | null
  N_GIPFEL: number
  N_WEGE: number
}

export interface RegionDetail {
  ID: number
  REGION: string
  NAME2: string | null
  NOTIZ: string | null
  LAND_ID: number | null
  LAND: string | null
  N_GEBIETE: number
  N_GIPFEL: number
  N_WEGE: number
  N_BEGEHUNGEN: number
  gebiete: RegionGebietItem[]
}

export interface Gebiet {
  ID: number
  GEBIET: string
  NAME2: string | null
  REGION_ID: number | null
  REGION: string | null
  LAND_ID?: number | null
  LAND?: string | null
  GESTEIN: string | null
  NOTIZ: string | null
  N_GIPFEL: number
  N_WEGE: number
}

export interface ChildGipfelItem {
  ID: number
  GIPFEL: string
  NAME2: string | null
  GIPFELTYP: string | null
  N_WEGE: number
  N_BEGEHUNGEN: number
}

export interface GebietDetail {
  ID: number
  GEBIET: string
  NAME2: string | null
  NOTIZ: string | null
  REGION_ID: number | null
  REGION: string | null
  LAND_ID: number | null
  LAND: string | null
  GESTEIN: string | null
  SKALA: string | null
  SKALA_AKZ: string | null
  N_GRUPPEN: number
  N_GIPFEL: number
  N_WEGE: number
  N_BEGEHUNGEN: number
  gruppen: WegeTreeGruppeItem[]
  gipfel: ChildGipfelItem[]
}

export interface GruppeDetail {
  ID: number
  GRUPPE: string
  NOTIZ: string | null
  GEBIET_ID: number | null
  GEBIET: string | null
  REGION_ID: number | null
  REGION: string | null
  LAND_ID: number | null
  LAND: string | null
  N_GIPFEL: number
  N_WEGE: number
  N_BEGEHUNGEN: number
  gipfel: ChildGipfelItem[]
}

export interface Grade {
  GRDX: number
  GRD: string | null
  GRDR: string | null
}

export interface Person {
  ID: number
  NAME: string | null
  VORNAME: string | null
  SPITZNAME: string | null
  /** Ascents shared with the logbook owner. */
  N_BEGEHUNGEN: number
}

export interface Owner {
  owner: Omit<Person, 'N_BEGEHUNGEN'> | null
}

export interface GipfelListItem {
  ID: number
  GIPFEL: string
  NAME2: string | null
  H: number | null
  GEBIET: string | null
  GEBIET_ID: number | null
  GIPFELTYP: string | null
  N_WEGE: number
  N_BEGEHUNGEN: number
}

export interface GipfelParams extends PageParams {
  gebiet_id?: number
  search?: string
}

export interface GipfelWeg {
  ID: number
  WEG: string
  GRDX: number | null
  GRAD_TEXT: string | null
  QW?: number | null
  N_BEGEHUNGEN: number
}

export interface GipfelDetail {
  ID: number
  GIPFEL: string
  GEBIET_ID?: number | null
  GEBIET: string | null
  GRUPPE_ID?: number | null
  GRUPPE?: string | null
  REGION_ID?: number | null
  REGION: string | null
  LAND_ID?: number | null
  LAND?: string | null
  H: number | null
  NOTIZ: string | null
  wege: GipfelWeg[]
}

export interface WegListItem {
  ID: number
  WEG: string | null
  GRDX: number | null
  GRAD_TEXT: string | null
  QW?: number | null
  GIPFEL: string | null
  GIPFEL_ID: number
  GRUPPE_ID?: number | null
  GRUPPE?: string | null
  GEBIET: string | null
  GEBIET_ID: number | null
  REGION_ID?: number | null
  REGION?: string | null
  LAND_ID?: number | null
  LAND?: string | null
  N_BEGEHUNGEN: number
  CHARAKTER: string | null
  SICHERUNG: string | null
}

export interface WegeFilterParams {
  land_id?: number
  region_id?: number
  gebiet_id?: number
  gruppe_id?: number
  gipfel_id?: number
  grdx_min?: number
  grdx_max?: number
  search?: string
  only_mine?: boolean
}

export interface WegeParams extends PageParams, WegeFilterParams {}

export type WegeTreeLevel = 'land' | 'region' | 'gebiet' | 'gebiet_children' | 'gruppe_gipfel' | 'wege'

export interface WegeTreeParams extends WegeFilterParams {
  level: WegeTreeLevel
  parent_id?: number
}

export interface WegeTreeLandItem {
  ID: number
  LAND: string
  N_WEGE: number
}

export interface WegeTreeRegionItem {
  ID: number
  REGION: string
  N_WEGE: number
}

export interface WegeTreeGebietItem {
  ID: number
  GEBIET: string
  N_WEGE: number
}

export interface WegeTreeGruppeItem {
  ID: number
  GRUPPE: string
  N_GIPFEL: number
  N_WEGE: number
}

export interface WegeTreeGipfelItem {
  ID: number
  GIPFEL: string
  NAME2: string | null
  N_WEGE: number
}

export interface WegeTreeWegItem {
  ID: number
  WEG: string | null
  NAME2: string | null
  GRDX: number | null
  GRAD_TEXT: string | null
  GRDXOU?: number | null
  GRAD_OU_TEXT?: string | null
  GRDXRP?: number | null
  GRAD_RP_TEXT?: string | null
  QW: number | null
  N_BEGEHUNGEN: number
  CHARAKTER: string | null
  SICHERUNG: string | null
}

export type WegeTreeResponse =
  | { level: 'land'; items: WegeTreeLandItem[] }
  | { level: 'region'; items: WegeTreeRegionItem[] }
  | { level: 'gebiet'; items: WegeTreeGebietItem[] }
  | { level: 'gebiet_children'; gruppen: WegeTreeGruppeItem[]; gipfel: WegeTreeGipfelItem[] }
  | { level: 'gruppe_gipfel'; items: WegeTreeGipfelItem[] }
  | { level: 'wege'; items: WegeTreeWegItem[] }

export interface WegBegehung {
  ID: number
  DATUM: string | null
  PARTNER: string | null
  STIL: string | null
  /** Computed by the API: the logbook owner is in the rope team. */
  EIGENE: boolean
}

export interface WegDetail {
  ID: number
  WEG: string | null
  GIPFEL_ID?: number | null
  GIPFEL: string | null
  GRUPPE_ID?: number | null
  GRUPPE?: string | null
  GEBIET_ID?: number | null
  GEBIET: string | null
  REGION_ID?: number | null
  REGION: string | null
  LAND_ID?: number | null
  LAND?: string | null
  GRDX: number | null
  GRAD_TEXT: string | null
  GRDXOU: number | null
  GRAD_OU_TEXT?: string | null
  GRDXRP: number | null
  GRAD_RP_TEXT?: string | null
  GRDO?: string | null
  SKALA?: string | null
  SKALA_AKZ?: string | null
  QW: number | null
  BESCHREIBUNG: string | null
  CRUX: string | null
  TIPP: string | null
  charakter: { CHARAKTER: string }[]
  sicherung: { SIART: string }[]
  anforderung: { ANFORDERUNG: string }[]
  neigung: { NEIGUNG: string }[]
  begehungen: WegBegehung[]
}

export type OwnerRole = 'lead' | 'follow' | 'attempt' | 'other'

export interface RoleSplitCounts {
  N_TOTAL: number
  N_LEAD: number
  N_FOLLOW: number
  N_ATTEMPTS: number
  N_OTHER: number
}

export interface BegehungListItem {
  ID: number
  DATUM: string | null
  WEG: string | null
  GRDX: number | null
  GRAD_TEXT: string | null
  GIPFEL: string | null
  GEBIET: string | null
  PARTNER: string | null
  STIL: string | null
  /** Computed by the API: the logbook owner's own entry is an attempt. */
  VERSUCH: boolean
  /** Computed by the API: the logbook owner is in the rope team (or DB is ownerless). */
  EIGENE?: boolean
  OWNER_ROLE?: OwnerRole
}

export interface BegehungenParams extends PageParams {
  person_id?: number
  year?: number
  only_mine?: boolean
}

export interface TemporalFilterParams {
  person_id?: number
  only_mine?: boolean
}

export type BegehungenTreeLevel = 'year' | 'month' | 'day'

export interface BegehungenTreeParams extends TemporalFilterParams {
  level: BegehungenTreeLevel
  year?: number
  month?: number
}

export interface BegehungenTreeYearItem extends RoleSplitCounts {
  YEAR: number
  N_TAGE: number
  N_NOTIZEN: number
}

export interface BegehungenTreeMonthItem extends RoleSplitCounts {
  YEAR: number
  MONTH: number
  N_TAGE: number
  N_NOTIZEN: number
}

export interface BegehungenTreeDayItem extends RoleSplitCounts {
  DATUM: string
  YEAR: number
  MONTH: number
  DAY: number
  N_NOTIZEN: number
  GEBIETE: string | null
}

export type BegehungenTreeResponse =
  | { level: 'year'; items: BegehungenTreeYearItem[] }
  | { level: 'month'; items: BegehungenTreeMonthItem[] }
  | { level: 'day'; items: BegehungenTreeDayItem[] }

export interface TemporalSummary extends RoleSplitCounts {
  N_TAGE: number
  N_WEGE: number
  N_GIPFEL: number
  N_GEBIETE: number
  N_NOTIZEN: number
}

export interface YearHeatmapDay extends RoleSplitCounts {
  DATUM: string
  YEAR: number
  MONTH: number
  DAY: number
  N_NOTIZEN: number
}

export interface BegehungenYearDetail {
  YEAR: number
  summary: TemporalSummary
  months: BegehungenTreeMonthItem[]
  days: YearHeatmapDay[]
}

export interface BegehungenMonthDayItem extends YearHeatmapDay {
  GEBIETE: string | null
  GIPFEL: string | null
}

export interface BegehungenMonthDetail {
  YEAR: number
  MONTH: number
  summary: TemporalSummary
  days: BegehungenMonthDayItem[]
}

export interface Tagesnotiz {
  ID: number
  DATUM: string
  NUTZER: number
  TITEL: string | null
  NOTIZ: string | null
  PRIVAT: 'F' | 'T'
  DRUCKEN: 'F' | 'T'
}

export interface TagesnotizCreateInput {
  DATUM: string
  TITEL?: string | null
  NOTIZ?: string | null
  PRIVAT?: 'F' | 'T'
}

export interface TagesnotizUpdateInput {
  DATUM?: string
  TITEL?: string | null
  NOTIZ?: string | null
  PRIVAT?: 'F' | 'T'
}

export interface BegehungenDayItem extends BegehungListItem {
  POSNR: number | null
  NOTIZ: string | null
  WEG_ID: number
  GIPFEL_ID: number
  GEBIET_ID: number | null
  ART: string | null
  EIGENE: boolean
  OWNER_ROLE: OwnerRole
}

export interface BegehungenDayDetail {
  DATUM: string
  YEAR: number
  MONTH: number
  DAY: number
  summary: TemporalSummary
  tagesnotizen: Tagesnotiz[]
  items: BegehungenDayItem[]
}

export interface SeilschaftMember {
  ID: number
  VORNAME: string | null
  NAME: string | null
  SPITZNAME: string | null
  ART: string | null
  STIL: string | null
  GRDXBEG: number | null
  GRAD_BEG_TEXT: string | null
}

export interface BegehungDetail {
  ID: number
  DATUM: string | null
  WEG: string | null
  GIPFEL: string | null
  GEBIET: string | null
  REGION: string | null
  GRDX: number | null
  GRAD_TEXT: string | null
  NOTIZ: string | null
  seilschaft: SeilschaftMember[]
}

export interface StatsSummary {
  N_BEGEHUNGEN: number
  N_LEAD: number
  N_FOLLOW: number
  N_ATTEMPTS: number
  N_WEGE: number
  N_GIPFEL: number
  N_GEBIETE: number
  ERSTE: string | null
  LETZTE: string | null
}

export interface Stats {
  summary: StatsSummary
  per_year: { JAHR: string; N: number; N_LEAD: number; N_FOLLOW: number }[]
  grade_dist: { GRAD: string; N: number; N_LEAD: number; N_FOLLOW: number }[]
  top_partners: { NAME: string; N: number }[]
  areas_visited: { GEBIET: string; N_BEGEHUNGEN: number; N_GIPFEL: number }[]
}

export type BackupFormat = 'zip' | 'sqlite'

export interface BackupCounts {
  gebiete: number
  gipfel: number
  wege: number
  begehungen: number
}

export interface BackupPreviousInfo {
  exists: boolean
  filename: string
  size_bytes: number | null
  modified_at: string | null
}

export interface BackupStatus {
  exists: boolean
  filename: string
  size_bytes: number | null
  modified_at: string | null
  tables: number | null
  counts: BackupCounts | null
  writable_schema: boolean | null
  previous: BackupPreviousInfo
}

export interface BackupRestoreResult {
  restored: boolean
  input_format: BackupFormat
  previous_backup_created: boolean
  previous_backup_filename: string | null
  tables: number
  counts: BackupCounts
  manifest_verified: boolean
}
