// Fixtures shaped like the real API responses (see app.py).
import type {
  BegehungDetail,
  BegehungListItem,
  Gebiet,
  GipfelDetail,
  GipfelListItem,
  Grade,
  Owner,
  Page,
  Person,
  Region,
  Stats,
  WegDetail,
  WegListItem,
} from '../api/types.ts'

export const regionen: Region[] = [
  { ID: 1, REGION: 'Sächsische Schweiz', NAME2: null, LAND: 'Deutschland' },
  { ID: 2, REGION: 'Pfalz', NAME2: null, LAND: 'Deutschland' },
]

export const gebiete: Gebiet[] = [
  { ID: 12, GEBIET: 'Schrammsteine', NAME2: null, REGION_ID: 1, REGION: 'Sächsische Schweiz', GESTEIN: 'Sandstein', NOTIZ: null, N_GIPFEL: 80, N_WEGE: 1500 },
  { ID: 13, GEBIET: 'Rathen', NAME2: null, REGION_ID: 1, REGION: 'Sächsische Schweiz', GESTEIN: 'Sandstein', NOTIZ: null, N_GIPFEL: 140, N_WEGE: 2000 },
  { ID: 20, GEBIET: 'Dahner Felsenland', NAME2: null, REGION_ID: 2, REGION: 'Pfalz', GESTEIN: 'Sandstein', NOTIZ: null, N_GIPFEL: 60, N_WEGE: 900 },
]

export const grades: Grade[] = [
  { GRDX: 0, GRD: null, GRDR: '?' },
  { GRDX: 5, GRD: 'IV', GRDR: 'IV' },
  { GRDX: 7, GRD: 'VI', GRDR: 'VI' },
  { GRDX: 9, GRD: 'VIIb', GRDR: 'VIIb' },
]

export const personen: Person[] = [
  { ID: 83, NAME: 'Muster', VORNAME: 'Max', SPITZNAME: null, N_BEGEHUNGEN: 2987 },
  { ID: 5, NAME: 'Berg', VORNAME: 'Erika', SPITZNAME: 'Riki', N_BEGEHUNGEN: 400 },
]

export function page<T>(items: T[], pageNo = 1, total = items.length, pageSize = 50): Page<T> {
  return { total, page: pageNo, page_size: pageSize, items }
}

export const gipfelList: GipfelListItem[] = [
  { ID: 88, GIPFEL: 'Schrammtorwächter', NAME2: 'Wächter', H: 410, GEBIET: 'Schrammsteine', GEBIET_ID: 12, GIPFELTYP: 'Gipfel', N_WEGE: 2, N_BEGEHUNGEN: 5 },
  { ID: 89, GIPFEL: 'Falkenstein', NAME2: null, H: null, GEBIET: 'Schrammsteine', GEBIET_ID: 12, GIPFELTYP: null, N_WEGE: 40, N_BEGEHUNGEN: 12 },
]

export const gipfelDetail: GipfelDetail = {
  ID: 88,
  GIPFEL: 'Schrammtorwächter',
  GEBIET: 'Schrammsteine',
  REGION: 'Sächsische Schweiz',
  H: 410,
  NOTIZ: 'Aussichtsreich',
  wege: [
    { ID: 7, WEG: 'Alter Weg', GRDX: 5, GRAD_TEXT: 'IV', N_BEGEHUNGEN: 3 },
    { ID: 8, WEG: 'Westkante', GRDX: 9, GRAD_TEXT: 'VIIb', N_BEGEHUNGEN: 2 },
  ],
}

export const wegList: WegListItem[] = [
  { ID: 7, WEG: 'Alter Weg', GRDX: 5, GRAD_TEXT: 'IV', GIPFEL: 'Schrammtorwächter', GIPFEL_ID: 88, GEBIET: 'Schrammsteine', GEBIET_ID: 12, N_BEGEHUNGEN: 3, CHARAKTER: 'Kamin, Riss', SICHERUNG: 'Ring' },
  { ID: 8, WEG: 'Westkante', GRDX: 9, GRAD_TEXT: 'VIIb', GIPFEL: 'Schrammtorwächter', GIPFEL_ID: 88, GEBIET: 'Schrammsteine', GEBIET_ID: 12, N_BEGEHUNGEN: 2, CHARAKTER: null, SICHERUNG: null },
]

export const wegDetail: WegDetail = {
  ID: 7,
  WEG: 'Alter Weg',
  GIPFEL: 'Schrammtorwächter',
  GEBIET: 'Schrammsteine',
  REGION: 'Sächsische Schweiz',
  GRDX: 5,
  GRAD_TEXT: 'IV',
  GRDXOU: null,
  GRDXRP: 7,
  GRAD_RP_TEXT: 'VI',
  QW: 2,
  BESCHREIBUNG: 'Durch den Kamin zum Gipfel.',
  CRUX: 'Ausstieg',
  TIPP: null,
  charakter: [{ CHARAKTER: 'Kamin' }],
  sicherung: [{ SIART: 'Ring' }],
  anforderung: [{ ANFORDERUNG: 'Ausdauer' }],
  neigung: [{ NEIGUNG: 'senkrecht' }],
  begehungen: [
    { ID: 501, DATUM: '2024-05-17', PARTNER: 'Erika Berg, Max Muster', STIL: 'af', EIGENE: true },
    { ID: 17, DATUM: '1906-04-01', PARTNER: 'Oscar Schuster', STIL: null, EIGENE: false },
  ],
}

export const owner: Owner = { owner: { ID: 83, NAME: 'Muster', VORNAME: 'Max', SPITZNAME: null } }

export const begehungList: BegehungListItem[] = [
  { ID: 501, DATUM: '2024-05-17', WEG: 'Alter Weg', GRDX: 5, GRAD_TEXT: 'IV', GIPFEL: 'Schrammtorwächter', GEBIET: 'Schrammsteine', PARTNER: 'Erika Berg,Max Muster', STIL: 'af', VERSUCH: false },
  { ID: 502, DATUM: '2024-04-01', WEG: 'Westkante', GRDX: 9, GRAD_TEXT: 'VIIb', GIPFEL: 'Schrammtorwächter', GEBIET: 'Schrammsteine', PARTNER: null, STIL: null, VERSUCH: true },
]

export const begehungDetail: BegehungDetail = {
  ID: 501,
  DATUM: '2024-05-17',
  WEG: 'Alter Weg',
  GIPFEL: 'Schrammtorwächter',
  GEBIET: 'Schrammsteine',
  REGION: 'Sächsische Schweiz',
  GRDX: 5,
  GRAD_TEXT: 'IV',
  NOTIZ: 'Schönes Wetter',
  seilschaft: [
    { ID: 1, VORNAME: 'Max', NAME: 'Muster', SPITZNAME: null, ART: 'Vorstieg', STIL: 'af', GRDXBEG: 5, GRAD_BEG_TEXT: 'IV' },
    { ID: 2, VORNAME: 'Erika', NAME: 'Berg', SPITZNAME: 'Riki', ART: 'Nachstieg', STIL: null, GRDXBEG: null, GRAD_BEG_TEXT: null },
  ],
}

export const stats: Stats = {
  summary: { N_BEGEHUNGEN: 3279, N_WEGE: 2500, N_GIPFEL: 1044, N_GEBIETE: 120, ERSTE: '1882-02-16', LETZTE: '2026-09-19' },
  per_year: [
    { JAHR: '2024', N: 120 },
    { JAHR: '2025', N: 140 },
  ],
  grade_dist: [
    { GRAD: 'IV', N: 300 },
    { GRAD: 'VIIb', N: 120 },
  ],
  top_partners: [{ NAME: 'Erika Berg', N: 400 }],
  areas_visited: [{ GEBIET: 'Schrammsteine', N_BEGEHUNGEN: 600, N_GIPFEL: 70 }],
}
