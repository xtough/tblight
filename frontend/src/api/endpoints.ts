import { getJson } from './client.ts'
import type {
  BegehungDetail,
  BegehungenParams,
  BegehungListItem,
  Gebiet,
  GipfelDetail,
  GipfelListItem,
  GipfelParams,
  Grade,
  Owner,
  Page,
  Person,
  Region,
  Stats,
  WegDetail,
  WegeParams,
  WegListItem,
} from './types.ts'

type Signal = AbortSignal | undefined

export const fetchRegionen = (signal?: Signal) => getJson<Region[]>('/regionen', undefined, signal)

export const fetchGebiete = (signal?: Signal) => getJson<Gebiet[]>('/gebiete', undefined, signal)

export const fetchGrades = (signal?: Signal) => getJson<Grade[]>('/grade_lookup', undefined, signal)

export const fetchPersonen = (signal?: Signal) => getJson<Person[]>('/personen', undefined, signal)

export const fetchOwner = (signal?: Signal) => getJson<Owner>('/owner', undefined, signal)

export const fetchGipfel = (params: GipfelParams, signal?: Signal) =>
  getJson<Page<GipfelListItem>>('/gipfel', params, signal)

export const fetchGipfelDetail = (id: number, signal?: Signal) =>
  getJson<GipfelDetail>(`/gipfel/${id}`, undefined, signal)

export const fetchWege = (params: WegeParams, signal?: Signal) =>
  getJson<Page<WegListItem>>('/wege', params, signal)

export const fetchWegDetail = (id: number, signal?: Signal) =>
  getJson<WegDetail>(`/wege/${id}`, undefined, signal)

export const fetchBegehungen = (params: BegehungenParams, signal?: Signal) =>
  getJson<Page<BegehungListItem>>('/begehungen', params, signal)

export const fetchBegehungDetail = (id: number, signal?: Signal) =>
  getJson<BegehungDetail>(`/begehungen/${id}`, undefined, signal)

export const fetchStats = (signal?: Signal) => getJson<Stats>('/stats', undefined, signal)
