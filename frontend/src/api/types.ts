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

export interface Region {
  ID: number
  REGION: string
  NAME2: string | null
  LAND: string | null
}

export interface Gebiet {
  ID: number
  GEBIET: string
  NAME2: string | null
  REGION_ID: number | null
  REGION: string | null
  GESTEIN: string | null
  NOTIZ: string | null
  N_GIPFEL: number
  N_WEGE: number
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
  N_BEGEHUNGEN: number
}

export interface GipfelDetail {
  ID: number
  GIPFEL: string
  GEBIET: string | null
  REGION: string | null
  H: number | null
  NOTIZ: string | null
  wege: GipfelWeg[]
}

export interface WegListItem {
  ID: number
  WEG: string | null
  GRDX: number | null
  GRAD_TEXT: string | null
  GIPFEL: string | null
  GIPFEL_ID: number
  GEBIET: string | null
  GEBIET_ID: number | null
  N_BEGEHUNGEN: number
  CHARAKTER: string | null
  SICHERUNG: string | null
}

export interface WegeParams extends PageParams {
  gebiet_id?: number
  grdx_min?: number
  grdx_max?: number
  search?: string
}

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
  GIPFEL: string | null
  GEBIET: string | null
  REGION: string | null
  GRDX: number | null
  GRAD_TEXT: string | null
  GRDXOU: number | null
  GRAD_OU_TEXT?: string | null
  GRDXRP: number | null
  GRAD_RP_TEXT?: string | null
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
}

export interface BegehungenParams extends PageParams {
  person_id?: number
  year?: number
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
  N_WEGE: number
  N_GIPFEL: number
  N_GEBIETE: number
  ERSTE: string | null
  LETZTE: string | null
}

export interface Stats {
  summary: StatsSummary
  per_year: { JAHR: string; N: number }[]
  grade_dist: { GRAD: string; N: number }[]
  top_partners: { NAME: string; N: number }[]
  areas_visited: { GEBIET: string; N_BEGEHUNGEN: number; N_GIPFEL: number }[]
}
