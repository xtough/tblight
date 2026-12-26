import { getBlob, getJson, postBinaryJson, sendJson } from './client.ts'
import type {
  BackupFormat,
  BackupRestoreResult,
  BackupStatus,
  BegehungDetail,
  BegehungenDayDetail,
  BegehungenMonthDetail,
  BegehungenParams,
  BegehungenTreeParams,
  BegehungenTreeResponse,
  BegehungenYearDetail,
  BegehungListItem,
  Gebiet,
  GebietDetail,
  GipfelDetail,
  GipfelListItem,
  GipfelParams,
  Grade,
  GruppeDetail,
  Land,
  LandDetail,
  Owner,
  Page,
  Person,
  Region,
  RegionDetail,
  Stats,
  Tagesnotiz,
  TagesnotizCreateInput,
  TagesnotizUpdateInput,
  TemporalFilterParams,
  WegDetail,
  WegeParams,
  WegeTreeParams,
  WegeTreeResponse,
  WegListItem,
} from './types.ts'

type Signal = AbortSignal | undefined

export const fetchLaender = (signal?: Signal) => getJson<Land[]>('/laender', undefined, signal)

export const fetchLandDetail = (id: number, signal?: Signal) =>
  getJson<LandDetail>(`/laender/${id}`, undefined, signal)

export const fetchRegionen = (signal?: Signal) => getJson<Region[]>('/regionen', undefined, signal)

export const fetchRegionDetail = (id: number, signal?: Signal) =>
  getJson<RegionDetail>(`/regionen/${id}`, undefined, signal)

export const fetchGebiete = (signal?: Signal) => getJson<Gebiet[]>('/gebiete', undefined, signal)

export const fetchGebietDetail = (id: number, signal?: Signal) =>
  getJson<GebietDetail>(`/gebiete/${id}`, undefined, signal)

export const fetchGruppeDetail = (id: number, signal?: Signal) =>
  getJson<GruppeDetail>(`/gipfelgruppen/${id}`, undefined, signal)

export const fetchGrades = (signal?: Signal) => getJson<Grade[]>('/grade_lookup', undefined, signal)

export const fetchPersonen = (signal?: Signal) => getJson<Person[]>('/personen', undefined, signal)

export const fetchOwner = (signal?: Signal) => getJson<Owner>('/owner', undefined, signal)

export const fetchGipfel = (params: GipfelParams, signal?: Signal) =>
  getJson<Page<GipfelListItem>>('/gipfel', params, signal)

export const fetchGipfelDetail = (id: number, signal?: Signal) =>
  getJson<GipfelDetail>(`/gipfel/${id}`, undefined, signal)

export const fetchWege = (params: WegeParams, signal?: Signal) =>
  getJson<Page<WegListItem>>('/wege', params, signal)

export const fetchWegeTree = (params: WegeTreeParams, signal?: Signal) =>
  getJson<WegeTreeResponse>('/wege/tree', params, signal)

export const fetchWegDetail = (id: number, signal?: Signal) =>
  getJson<WegDetail>(`/wege/${id}`, undefined, signal)

export const fetchBegehungen = (params: BegehungenParams, signal?: Signal) =>
  getJson<Page<BegehungListItem>>('/begehungen', params, signal)

export const fetchBegehungenTree = (params: BegehungenTreeParams, signal?: Signal) =>
  getJson<BegehungenTreeResponse>('/begehungen/tree', params, signal)

export const fetchBegehungenYear = (year: number, params?: TemporalFilterParams, signal?: Signal) =>
  getJson<BegehungenYearDetail>(`/begehungen/zeit/${year}`, params, signal)

export const fetchBegehungenMonth = (year: number, month: number, params?: TemporalFilterParams, signal?: Signal) =>
  getJson<BegehungenMonthDetail>(`/begehungen/zeit/${year}/${month}`, params, signal)

export const fetchBegehungenDay = (
  year: number,
  month: number,
  day: number,
  params?: TemporalFilterParams,
  signal?: Signal,
) => getJson<BegehungenDayDetail>(`/begehungen/zeit/${year}/${month}/${day}`, params, signal)

export const fetchBegehungDetail = (id: number, signal?: Signal) =>
  getJson<BegehungDetail>(`/begehungen/${id}`, undefined, signal)

export const createTagesnotiz = (payload: TagesnotizCreateInput, signal?: Signal) =>
  sendJson<Tagesnotiz>('POST', '/tagesnotizen', payload, signal)

export const updateTagesnotiz = (id: number, payload: TagesnotizUpdateInput, signal?: Signal) =>
  sendJson<Tagesnotiz>('PUT', `/tagesnotizen/${id}`, payload, signal)

export const deleteTagesnotiz = (id: number, signal?: Signal) =>
  sendJson<{ deleted: { TAGESNOTIZ: number } }>('DELETE', `/tagesnotizen/${id}`, undefined, signal)

export const fetchStats = (signal?: Signal) => getJson<Stats>('/stats', undefined, signal)

export const fetchBackupStatus = (signal?: Signal) => getJson<BackupStatus>('/backup/status', undefined, signal)

export const downloadBackup = (format: BackupFormat, signal?: Signal) =>
  getBlob('/backup', { format }, signal)

export const restoreBackup = (file: Blob, signal?: Signal) =>
  postBinaryJson<BackupRestoreResult>(
    '/backup/restore',
    file,
    file.type || 'application/octet-stream',
    signal,
  )
