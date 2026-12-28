// Fixtures shaped like the real API responses (see app.py).
import type {
  BegehungDetail,
  BegehungenDayDetail,
  BegehungenMonthDetail,
  BegehungenTreeResponse,
  BegehungenYearDetail,
  BegehungListItem,
  Gebiet,
  GebietDetail,
  GipfelDetail,
  GipfelListItem,
  Grade,
  GruppeDetail,
  Land,
  LandDetail,
  Owner,
  Page,
  Person,
  PersonDetail,
  Region,
  RegionDetail,
  Stats,
  WegDetail,
  WegeTreeResponse,
  WegListItem,
} from '../api/types.ts'

export const laender: Land[] = [
  { ID: 34, LAND: 'Deutschland', NKZ: 'D' },
  { ID: 33, LAND: 'Tschechische Republik', NKZ: 'CZ' },
]

export const regionen: Region[] = [
  { ID: 1, REGION: 'Sächsische Schweiz', NAME2: null, LAND_ID: 34, LAND: 'Deutschland' },
  { ID: 2, REGION: 'Pfalz', NAME2: null, LAND_ID: 34, LAND: 'Deutschland' },
]

export const gebiete: Gebiet[] = [
  { ID: 12, GEBIET: 'Schrammsteine', NAME2: null, REGION_ID: 1, REGION: 'Sächsische Schweiz', LAND_ID: 34, LAND: 'Deutschland', GESTEIN: 'Sandstein', NOTIZ: null, N_GIPFEL: 80, N_WEGE: 1500 },
  { ID: 13, GEBIET: 'Rathen', NAME2: null, REGION_ID: 1, REGION: 'Sächsische Schweiz', LAND_ID: 34, LAND: 'Deutschland', GESTEIN: 'Sandstein', NOTIZ: null, N_GIPFEL: 140, N_WEGE: 2000 },
  { ID: 20, GEBIET: 'Dahner Felsenland', NAME2: null, REGION_ID: 2, REGION: 'Pfalz', LAND_ID: 34, LAND: 'Deutschland', GESTEIN: 'Sandstein', NOTIZ: null, N_GIPFEL: 60, N_WEGE: 900 },
]

export const grades: Grade[] = [
  { GRDX: 0, GRD: null, GRDR: '?' },
  { GRDX: 5, GRD: 'IV', GRDR: 'IV' },
  { GRDX: 7, GRD: 'VI', GRDR: 'VI' },
  { GRDX: 9, GRD: 'VIIb', GRDR: 'VIIb' },
]

export const personen: Person[] = [
  {
    ID: 83,
    NAME: 'Muster',
    VORNAME: 'Max',
    SPITZNAME: null,
    N_BEGEHUNGEN: 2987,
    LAST_DATUM: '2026-09-19',
    IS_OWNER: true,
    IS_SEILPARTNER: false,
    IS_NUTZER: true,
  },
  {
    ID: 5,
    NAME: 'Berg',
    VORNAME: 'Erika',
    SPITZNAME: 'Riki',
    N_BEGEHUNGEN: 400,
    LAST_DATUM: '2024-05-17',
    IS_OWNER: false,
    IS_SEILPARTNER: true,
    IS_NUTZER: false,
  },
  {
    ID: 99,
    NAME: 'Kletter',
    VORNAME: 'Anton',
    SPITZNAME: null,
    N_BEGEHUNGEN: 0,
    LAST_DATUM: null,
    IS_OWNER: false,
    IS_SEILPARTNER: false,
    IS_NUTZER: false,
  },
]

export const personDetail: PersonDetail = {
  ID: 5,
  NAME: 'Berg',
  VORNAME: 'Erika',
  SPITZNAME: 'Riki',
  GEB: '1984-03-11',
  GEST: null,
  NOTIZ: 'Stammseilpartnerin',
  PRIOR: 3,
  IS_OWNER: false,
  IS_SEILPARTNER: true,
  IS_NUTZER: false,
  summary: {
    N_BEGEHUNGEN: 2,
    N_LEAD: 1,
    N_FOLLOW: 1,
    N_ATTEMPTS: 0,
    ERSTE: '2023-06-10',
    LETZTE: '2024-05-17',
    MAX_GRDX: 9,
    MAX_GRAD_TEXT: 'VIIb',
    top_areas: [{ GEBIET_ID: 12, GEBIET: 'Schrammsteine', N_BEGEHUNGEN: 2 }],
  },
  begehungen: [
    {
      ID: 501,
      DATUM: '2024-05-17',
      WEG_ID: 7,
      WEG: 'Alter Weg',
      GRDX: 5,
      GRAD_TEXT: 'IV',
      GIPFEL_ID: 88,
      GIPFEL: 'Schrammtorwächter',
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      ART: 'Nachstieg',
      STIL: 'af',
      VERSUCH: false,
      OWNER_ROLE: 'lead',
      NOTIZ: 'Schönes Wetter',
    },
    {
      ID: 490,
      DATUM: '2023-06-10',
      WEG_ID: 8,
      WEG: 'Westkante',
      GRDX: 9,
      GRAD_TEXT: 'VIIb',
      GIPFEL_ID: 88,
      GIPFEL: 'Schrammtorwächter',
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      ART: 'Vorstieg',
      STIL: 'RP',
      VERSUCH: false,
      OWNER_ROLE: 'follow',
      NOTIZ: null,
    },
  ],
}

export function page<T>(items: T[], pageNo = 1, total = items.length, pageSize = 50): Page<T> {
  return { total, page: pageNo, page_size: pageSize, items }
}

export const gipfelList: GipfelListItem[] = [
  { ID: 88, GIPFEL: 'Schrammtorwächter', NAME2: 'Wächter', H: 410, GPS_B: null, GPS_L: null, GEBIET: 'Schrammsteine', GEBIET_ID: 12, GIPFELTYP: 'Gipfel', N_WEGE: 2, N_BEGEHUNGEN: 5 },
  { ID: 89, GIPFEL: 'Falkenstein', NAME2: null, H: null, GPS_B: null, GPS_L: null, GEBIET: 'Schrammsteine', GEBIET_ID: 12, GIPFELTYP: null, N_WEGE: 40, N_BEGEHUNGEN: 12 },
]

export const landDetail: LandDetail = {
  ID: 34,
  LAND: 'Deutschland',
  NKZ: 'D',
  N_REGIONEN: 2,
  N_GEBIETE: 3,
  N_GIPFEL: 280,
  N_WEGE: 4400,
  N_BEGEHUNGEN: 500,
  regionen: [
    { ID: 2, REGION: 'Pfalz', NAME2: null, N_GEBIETE: 1, N_WEGE: 900 },
    { ID: 1, REGION: 'Sächsische Schweiz', NAME2: null, N_GEBIETE: 2, N_WEGE: 3500 },
  ],
}

export const regionDetail: RegionDetail = {
  ID: 1,
  B: null,
  REGION: 'Sächsische Schweiz',
  NAME2: 'Elbsandsteingebirge',
  NOTIZ: 'Sandsteinklettern',
  LAND_ID: 34,
  LAND: 'Deutschland',
  N_GEBIETE: 2,
  N_GIPFEL: 220,
  N_WEGE: 3500,
  N_BEGEHUNGEN: 450,
  gebiete: [
    { ID: 13, GEBIET: 'Rathen', NAME2: null, N_GIPFEL: 140, N_WEGE: 2000 },
    { ID: 12, GEBIET: 'Schrammsteine', NAME2: null, N_GIPFEL: 80, N_WEGE: 1500 },
  ],
}

export const gebietDetail: GebietDetail = {
  ID: 12,
  Q: null,
  B: null,
  GESTEIN_ID: 1,
  SKALA_ID: 1,
  GEBIET: 'Schrammsteine',
  NAME2: null,
  NOTIZ: 'Beliebtes Gebiet',
  REGION_ID: 1,
  REGION: 'Sächsische Schweiz',
  LAND_ID: 34,
  LAND: 'Deutschland',
  GESTEIN: 'Sandstein',
  SKALA: 'sächsisch',
  SKALA_AKZ: 'sächs.',
  N_GRUPPEN: 1,
  N_GIPFEL: 2,
  N_WEGE: 3,
  N_BEGEHUNGEN: 6,
  gruppen: [{ ID: 40, GRUPPE: 'Gruppe am Falkenstein', N_GIPFEL: 1, N_WEGE: 1 }],
  gipfel: [{ ID: 88, GIPFEL: 'Schrammtorwächter', NAME2: 'Wächter', GIPFELTYP: 'Gipfel', N_WEGE: 2, N_BEGEHUNGEN: 5 }],
}

export const gruppeDetail: GruppeDetail = {
  ID: 40,
  QGR: null,
  KINDFGR: null,
  KINDFGR_HINT: null,
  B: null,
  GRUPPE: 'Gruppe am Falkenstein',
  NOTIZ: 'Markante Gruppe',
  GEBIET_ID: 12,
  GEBIET: 'Schrammsteine',
  REGION_ID: 1,
  REGION: 'Sächsische Schweiz',
  LAND_ID: 34,
  LAND: 'Deutschland',
  N_GIPFEL: 1,
  N_WEGE: 1,
  N_BEGEHUNGEN: 1,
  gipfel: [{ ID: 89, GIPFEL: 'Falkenstein', NAME2: null, GIPFELTYP: 'Gipfel', N_WEGE: 1, N_BEGEHUNGEN: 1 }],
}

export const gipfelDetail: GipfelDetail = {
  ID: 88,
  KINDF: null,
  KINDF_HINT: null,
  STATUS: null,
  STATUS_TEXT: null,
  SPERRDATAB: null,
  SPERRDATBIS: null,
  OWNER_GIPFEL_NR: null,
  OWNER_N_BEGEHUNGEN: null,
  GIPFEL: 'Schrammtorwächter',
  GEBIET_ID: 12,
  GEBIET: 'Schrammsteine',
  GRUPPE_ID: null,
  GRUPPE: null,
  REGION_ID: 1,
  REGION: 'Sächsische Schweiz',
  LAND_ID: 34,
  LAND: 'Deutschland',
  GIPFELTYP: 'Gipfel',
  H: 410,
  NOTIZ: 'Aussichtsreich',
  wege: [
    { ID: 7, WEG: 'Alter Weg', NAME2: null, GRDX: 5, GRAD_TEXT: 'IV', GRDXOU: null, GRDXRP: null, QW: 2, NOTIZ: null, CRUX: null, TIPP: null, N_BEGEHUNGEN: 3 },
    { ID: 8, WEG: 'Westkante', NAME2: null, GRDX: 9, GRAD_TEXT: 'VIIb', GRDXOU: null, GRDXRP: null, QW: 0, NOTIZ: null, CRUX: null, TIPP: null, N_BEGEHUNGEN: 2 },
  ],
}

export const wegList: WegListItem[] = [
  { ID: 7, WEG: 'Alter Weg', NAME2: null, GRDX: 5, GRAD_TEXT: 'IV', GRDXOU: null, GRAD_OU_TEXT: null, GRDXRP: null, GRAD_RP_TEXT: null, QW: 2, BESCHREIBUNG: null, CRUX: null, TIPP: null, GIPFEL: 'Schrammtorwächter', GIPFEL_ID: 88, GRUPPE_ID: null, GRUPPE: null, GEBIET: 'Schrammsteine', GEBIET_ID: 12, REGION_ID: 1, REGION: 'Sächsische Schweiz', LAND_ID: 34, LAND: 'Deutschland', N_BEGEHUNGEN: 3, CHARAKTER: 'Kamin, Riss', SICHERUNG: 'Ring' },
  { ID: 8, WEG: 'Westkante', NAME2: null, GRDX: 9, GRAD_TEXT: 'VIIb', GRDXOU: null, GRAD_OU_TEXT: null, GRDXRP: null, GRAD_RP_TEXT: null, QW: 0, BESCHREIBUNG: null, CRUX: null, TIPP: null, GIPFEL: 'Schrammtorwächter', GIPFEL_ID: 88, GRUPPE_ID: null, GRUPPE: null, GEBIET: 'Schrammsteine', GEBIET_ID: 12, REGION_ID: 1, REGION: 'Sächsische Schweiz', LAND_ID: 34, LAND: 'Deutschland', N_BEGEHUNGEN: 2, CHARAKTER: null, SICHERUNG: null },
]

export function wegTree(url: URL): WegeTreeResponse {
  const level = url.searchParams.get('level') ?? 'land'
  const parentId = Number(url.searchParams.get('parent_id') ?? 0)
  switch (level) {
    case 'land':
      return { level: 'land', items: [{ ID: 34, LAND: 'Deutschland', N_WEGE: 2 }] }
    case 'region':
      return { level: 'region', items: [{ ID: 1, REGION: 'Sächsische Schweiz', N_WEGE: 2 }] }
    case 'gebiet':
      return { level: 'gebiet', items: [{ ID: 12, GEBIET: 'Schrammsteine', N_WEGE: 2 }] }
    case 'gebiet_children':
      return {
        level: 'gebiet_children',
        gruppen: [{ ID: 40, GRUPPE: 'Gruppe am Falkenstein', N_GIPFEL: 1, N_WEGE: 1 }],
        gipfel: [{ ID: 88, GIPFEL: 'Schrammtorwächter', NAME2: null, N_WEGE: 2 }],
      }
    case 'gruppe_gipfel':
      return {
        level: 'gruppe_gipfel',
        items: [{ ID: 89, GIPFEL: 'Falkenstein', NAME2: null, N_WEGE: 1 }],
      }
    case 'wege':
      if (parentId === 89) {
        return {
          level: 'wege',
          items: [
            { ID: 9, WEG: 'Turnerweg', NAME2: null, GRDX: 5, GRAD_TEXT: 'IV', GRDXOU: null, GRAD_OU_TEXT: null, GRDXRP: null, GRAD_RP_TEXT: null, QW: 3, N_BEGEHUNGEN: 1, CHARAKTER: 'Kamin', SICHERUNG: null },
          ],
        }
      }
      return {
        level: 'wege',
        items: [
          { ID: 7, WEG: 'Alter Weg', NAME2: null, GRDX: 5, GRAD_TEXT: 'IV', GRDXOU: null, GRAD_OU_TEXT: null, GRDXRP: null, GRAD_RP_TEXT: null, QW: 2, N_BEGEHUNGEN: 3, CHARAKTER: 'Kamin, Riss', SICHERUNG: 'Ring' },
          { ID: 8, WEG: 'Westkante', NAME2: null, GRDX: 9, GRAD_TEXT: 'VIIb', GRDXOU: null, GRAD_OU_TEXT: null, GRDXRP: null, GRAD_RP_TEXT: null, QW: 0, N_BEGEHUNGEN: 2, CHARAKTER: null, SICHERUNG: null },
        ],
      }
    default:
      return { level: 'land', items: [] }
  }
}

export const wegDetail: WegDetail = {
  ID: 7,
  WEG: 'Alter Weg',
  GIPFEL_ID: 88,
  GIPFEL: 'Schrammtorwächter',
  GRUPPE_ID: null,
  GRUPPE: null,
  GEBIET_ID: 12,
  GEBIET: 'Schrammsteine',
  REGION_ID: 1,
  REGION: 'Sächsische Schweiz',
  LAND_ID: 34,
  LAND: 'Deutschland',
  GRDX: 5,
  GRAD_TEXT: 'IV',
  GRDXOU: 6,
  GRAD_OU_TEXT: 'V',
  GRDXRP: 7,
  GRAD_RP_TEXT: 'VI',
  GRDO: '5+',
  SKALA: 'UIAA',
  SKALA_AKZ: 'UIAA',
  QW: 2,
  BESCHREIBUNG: 'Durch den Kamin zum Gipfel.',
  CRUX: 'Ausstieg',
  TIPP: null,
  charakter: [{ CHARAKTER: 'Kamin' }],
  sicherung: [{ SIART: 'Ring' }],
  anforderung: [{ ANFORDERUNG: 'Ausdauer' }],
  neigung: [{ NEIGUNG: 'senkrecht' }],
  W_KKF_KLASSIKER: false,
  lage: [],
  eignung: [],
  info: [],
  parent_weg: null,
  varianten: [],
  msl: { status: 'absent', records: [] },
  begehungen: [
    { ID: 501, DATUM: '2024-05-17', NOTIZ: null, PARTNER: 'Erika Berg, Max Muster', STIL: 'af', ART: 'Vorstieg', EIGENE: true },
    { ID: 17, DATUM: '1906-04-01', NOTIZ: null, PARTNER: 'Oscar Schuster', STIL: null, ART: null, EIGENE: false },
  ],
}

export const owner: Owner = { owner: { ID: 83, NAME: 'Muster', VORNAME: 'Max', SPITZNAME: null } }

export const begehungList: BegehungListItem[] = [
  { ID: 501, DATUM: '2024-05-17', NOTIZ: null, WEG: 'Alter Weg', WEG_ID: 7, GRDX: 5, GRAD_TEXT: 'IV', GIPFEL: 'Schrammtorwächter', GIPFEL_ID: 88, GEBIET: 'Schrammsteine', GEBIET_ID: 12, PARTNER: 'Erika Berg,Max Muster', STIL: 'af', VERSUCH: false, EIGENE: true, OWNER_ROLE: 'lead' },
  { ID: 502, DATUM: '2024-04-01', NOTIZ: null, WEG: 'Westkante', WEG_ID: 8, GRDX: 9, GRAD_TEXT: 'VIIb', GIPFEL: 'Schrammtorwächter', GIPFEL_ID: 88, GEBIET: 'Schrammsteine', GEBIET_ID: 12, PARTNER: null, STIL: null, VERSUCH: true, EIGENE: true, OWNER_ROLE: 'attempt' },
]

export function begehungTree(url: URL): BegehungenTreeResponse {
  const level = url.searchParams.get('level') ?? 'year'
  const onlyMine = url.searchParams.get('only_mine') !== 'false'
  if (level === 'year') {
    const items = [
      { YEAR: 2024, N_TOTAL: 2, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_TAGE: 2, N_NOTIZEN: 1 },
    ]
    if (!onlyMine) {
      items.push({ YEAR: 1906, N_TOTAL: 1, N_LEAD: 0, N_FOLLOW: 0, N_ATTEMPTS: 0, N_OTHER: 1, N_TAGE: 1, N_NOTIZEN: 0 })
    }
    return { level: 'year', items }
  }
  if (level === 'month') {
    return {
      level: 'month',
      items: [
        { YEAR: 2024, MONTH: 5, N_TOTAL: 1, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 0, N_OTHER: 0, N_TAGE: 1, N_NOTIZEN: 1 },
        { YEAR: 2024, MONTH: 4, N_TOTAL: 1, N_LEAD: 0, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_TAGE: 1, N_NOTIZEN: 0 },
      ],
    }
  }
  return {
    level: 'day',
    items: [
      { DATUM: '2024-05-17', YEAR: 2024, MONTH: 5, DAY: 17, N_TOTAL: 2, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_NOTIZEN: 1, GEBIETE: 'Schrammsteine' },
    ],
  }
}

export const begehungYearDetail: BegehungenYearDetail = {
  YEAR: 2024,
  summary: { N_TOTAL: 2, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_TAGE: 2, N_WEGE: 2, N_GIPFEL: 1, N_GEBIETE: 1, N_NOTIZEN: 1 },
  months: [
    { YEAR: 2024, MONTH: 5, N_TOTAL: 1, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 0, N_OTHER: 0, N_TAGE: 1, N_NOTIZEN: 1 },
    { YEAR: 2024, MONTH: 4, N_TOTAL: 1, N_LEAD: 0, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_TAGE: 1, N_NOTIZEN: 0 },
  ],
  days: [
    { DATUM: '2024-04-01', YEAR: 2024, MONTH: 4, DAY: 1, N_TOTAL: 1, N_LEAD: 0, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_NOTIZEN: 0 },
    { DATUM: '2024-05-17', YEAR: 2024, MONTH: 5, DAY: 17, N_TOTAL: 2, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_NOTIZEN: 1 },
  ],
}

export const begehungMonthDetail: BegehungenMonthDetail = {
  YEAR: 2024,
  MONTH: 5,
  summary: { N_TOTAL: 2, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_TAGE: 1, N_WEGE: 2, N_GIPFEL: 1, N_GEBIETE: 1, N_NOTIZEN: 1 },
  days: [
    {
      DATUM: '2024-05-17',
      YEAR: 2024,
      MONTH: 5,
      DAY: 17,
      N_TOTAL: 2,
      N_LEAD: 1,
      N_FOLLOW: 0,
      N_ATTEMPTS: 1,
      N_OTHER: 0,
      N_NOTIZEN: 1,
      GEBIETE: 'Schrammsteine',
      GIPFEL: 'Schrammtorwächter',
    },
  ],
}

export const begehungDayDetail: BegehungenDayDetail = {
  DATUM: '2024-05-17',
  YEAR: 2024,
  MONTH: 5,
  DAY: 17,
  summary: { N_TOTAL: 2, N_LEAD: 1, N_FOLLOW: 0, N_ATTEMPTS: 1, N_OTHER: 0, N_TAGE: 1, N_WEGE: 2, N_GIPFEL: 1, N_GEBIETE: 1, N_NOTIZEN: 1 },
  tagesnotizen: [
    { ID: 10, DATUM: '2024-05-17', NUTZER: 1, TITEL: 'Frühlingstag', NOTIZ: 'Perfekte Reibung', PRIVAT: 'F', DRUCKEN: 'F' },
  ],
  items: [
    {
      ID: 501,
      DATUM: '2024-05-17',
      POSNR: 1,
      NOTIZ: 'Schönes Wetter',
      WEG_ID: 7,
      WEG: 'Alter Weg',
      GRDX: 5,
      GRAD_TEXT: 'IV',
      GIPFEL_ID: 88,
      GIPFEL: 'Schrammtorwächter',
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      PARTNER: 'Erika Berg,Max Muster',
      STIL: 'af',
      ART: 'Vorstieg',
      VERSUCH: false,
      EIGENE: true,
      OWNER_ROLE: 'lead',
    },
    {
      ID: 502,
      DATUM: '2024-05-17',
      POSNR: 2,
      NOTIZ: null,
      WEG_ID: 8,
      WEG: 'Westkante',
      GRDX: 9,
      GRAD_TEXT: 'VIIb',
      GIPFEL_ID: 88,
      GIPFEL: 'Schrammtorwächter',
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      PARTNER: null,
      STIL: null,
      ART: 'Vorstieg',
      VERSUCH: true,
      EIGENE: true,
      OWNER_ROLE: 'attempt',
    },
  ],
}

export const begehungDetail: BegehungDetail = {
  ID: 501,
  GEZ: null,
  DU: 'F',
  DU_TEXT: null,
  OWNER_BEG_NR: null,
  OWNER_VORSTIEG_NR: null,
  WEG_ID: 7,
  DATUM: '2024-05-17',
  WEG: 'Alter Weg',
  GIPFEL: 'Schrammtorwächter',
  GEBIET: 'Schrammsteine',
  REGION: 'Sächsische Schweiz',
  GRDX: 5,
  GRAD_TEXT: 'IV',
  NOTIZ: 'Schönes Wetter',
  seilschaft: [
    { ID: 1, PERSON_ID: 83, ART_ID: 1, STIL_ID: 1, VERSUCH: 'F', V: 'T', POSNR: 1, NOTIZ: null, VORNAME: 'Max', NAME: 'Muster', SPITZNAME: null, ART: 'Vorstieg', STIL: 'af', GRDXBEG: 5, GRAD_BEG_TEXT: 'IV' },
    { ID: 2, PERSON_ID: 5, ART_ID: 2, STIL_ID: null, VERSUCH: 'F', V: 'F', POSNR: 2, NOTIZ: null, VORNAME: 'Erika', NAME: 'Berg', SPITZNAME: 'Riki', ART: 'Nachstieg', STIL: null, GRDXBEG: null, GRAD_BEG_TEXT: null },
  ],
}

export const stats: Stats = {
  summary: {
    N_BEGEHUNGEN: 3279,
    N_LEAD: 2279,
    N_FOLLOW: 1000,
    N_ATTEMPTS: 218,
    N_WEGE: 2500,
    N_GIPFEL: 1044,
    N_GEBIETE: 120,
    ERSTE: '1882-02-16',
    LETZTE: '2026-09-19',
  },
  per_year: [
    { JAHR: '2024', N: 120, N_LEAD: 80, N_FOLLOW: 40 },
    { JAHR: '2025', N: 140, N_LEAD: 100, N_FOLLOW: 40 },
  ],
  grade_dist: [
    { GRAD: 'IV', N: 300, N_LEAD: 210, N_FOLLOW: 90 },
    { GRAD: 'VIIb', N: 120, N_LEAD: 90, N_FOLLOW: 30 },
  ],
  top_partners: [{ NAME: 'Erika Berg', N: 400 }],
  areas_visited: [{ GEBIET: 'Schrammsteine', N_BEGEHUNGEN: 600, N_GIPFEL: 70 }],
}
