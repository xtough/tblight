import type { BegehungDetail, BegehungInput, SeilschaftInput, WegDetail } from '../api/types.ts'
import { flagInput, flagValue, optionalNumber } from './edit.ts'

export interface DraftPartner { key: string; person: string; role: string; style: string; attempt: boolean; note: string; grade: string; override: boolean }

export function localDate(date = new Date()): string {
  return `${String(date.getFullYear()).padStart(4, '0')}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

export function isExactDate(value: string | null | undefined): boolean {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const [year, month, day] = value.split('-').map(Number)
  if (!year || month === undefined || day === undefined || month < 1 || month > 12 || day < 1 || day > 31) return false
  const date = new Date(0)
  date.setUTCFullYear(year, month - 1, day)
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
}

export function newPartner(key: string, person?: number | null): DraftPartner {
  return { key, person: person == null ? '' : String(person), role: '1', style: '', attempt: false, note: '', grade: '', override: false }
}

export function initialTeam(detail: BegehungDetail | undefined, owner?: number | null): DraftPartner[] {
  return detail ? detail.seilschaft.map((row) => ({ key: `saved-${row.ID}`, person: String(row.PERSON_ID), role: String(row.ART_ID),
    style: row.STIL_ID == null ? '' : String(row.STIL_ID), attempt: flagInput(row.VERSUCH), note: row.NOTIZ ?? '',
    grade: row.GRDXBEG == null ? '' : String(row.GRDXBEG), override: true })) : owner == null ? [] : [newPartner('owner', owner)]
}

export function repeatTeam(detail: BegehungDetail): DraftPartner[] {
  return initialTeam(detail).map((row, index) => ({ ...row, key: `repeat-${index}`, note: '', grade: '', override: false }))
}

export function suggestedGrade(route: WegDetail | undefined, evaluation: number | null | undefined): number | null {
  const grade = evaluation === 2 ? route?.GRDXOU : evaluation === 3 ? route?.GRDXRP : route?.GRDX
  if (grade != null && grade > 0) return grade
  return route?.GRDX != null && route.GRDX > 0 ? route.GRDX : null
}

export function teamPayload(team: readonly DraftPartner[]): SeilschaftInput[] {
  return team.map((row) => {
    const person = optionalNumber(row.person, true)
    const role = optionalNumber(row.role, true)
    if (person == null || role == null) throw new RangeError('invalidNumber')
    return { PERSON_ID: person, ART: role, STIL: optionalNumber(row.style, true), VERSUCH: flagValue(row.attempt), NOTIZ: row.note || null,
      ...(row.override ? { GRDXBEG: optionalNumber(row.grade, true) } : {}) }
  })
}

export function ascentPayload(route: string, date: string, note: string, gez: string, team: readonly DraftPartner[], baseline: { route: string; date: string; note: string; gez: string; team: readonly DraftPartner[] }, existing: boolean): BegehungInput {
  const routeId = optionalNumber(route, true)
  if (routeId == null) throw new RangeError('invalidNumber')
  return { WEG_ID: routeId, DATUM: date,
    ...(!existing || note !== baseline.note ? { NOTIZ: note || null } : {}),
    ...((!existing && gez !== '') || (existing && gez !== baseline.gez) ? { GEZ: optionalNumber(gez, true) } : {}),
    ...(!existing || JSON.stringify(team) !== JSON.stringify(baseline.team) ? { seilschaft: teamPayload(team) } : {}) }
}
