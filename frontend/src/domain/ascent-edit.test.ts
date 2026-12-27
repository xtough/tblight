import { describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { ascentPayload, initialTeam, isExactDate, localDate, newPartner, repeatTeam, suggestedGrade, teamPayload } from './ascent-edit.ts'

describe('ascent edit conversion', () => {
  it('repeats identities, roles, styles, attempts and order but strips notes and overrides', () => {
    const detail = { ...fx.begehungDetail, seilschaft: fx.begehungDetail.seilschaft.toReversed().map((row) => ({ ...row, VERSUCH: 'T', NOTIZ: 'Do not copy' })) }
    const team = repeatTeam(detail)
    expect(team.map((row) => [row.person, row.role, row.style, row.attempt])).toEqual([['5', '2', '', true], ['83', '1', '1', true]])
    expect(team.every((row) => row.note === '' && row.grade === '' && !row.override)).toBe(true)
    expect(detail.seilschaft[0]!.NOTIZ).toBe('Do not copy')
  })
  it('validates exact calendar dates including years below 100', () => {
    for (const value of ['0001-01-01', '0099-12-31', '2000-02-29', '2024-02-29', '9999-12-31']) expect(isExactDate(value)).toBe(true)
    for (const value of [null, '', '2025', '2025-02-29', '1900-02-29', '2025-04-31', '0000-01-01']) expect(isExactDate(value)).toBe(false)
  })

  it('uses local date getters rather than UTC date slicing', () => {
    const date = new Date('2025-12-31T23:30:00Z')
    vi.spyOn(date, 'getFullYear').mockReturnValue(2026)
    vi.spyOn(date, 'getMonth').mockReturnValue(0)
    vi.spyOn(date, 'getDate').mockReturnValue(1)
    expect(localDate(date)).toBe('2026-01-01')
  })

  it('retains stored grades including null and notes until an explicit team edit', () => {
    const team = initialTeam(fx.begehungDetail)
    expect(team.map((row) => [row.grade, row.override])).toEqual([['5', true], ['', true]])
    const baseline = { route: '7', date: '2024-05-17', note: 'Schönes Wetter', gez: '', team }
    expect(ascentPayload('7', baseline.date, 'Changed', '', team, baseline, true)).toEqual({ WEG_ID: 7, DATUM: baseline.date, NOTIZ: 'Changed' })
    expect(teamPayload(team)[1]).toHaveProperty('GRDXBEG', null)
  })

  it('derives suggestions by style and falls back without original-grade conversion', () => {
    expect(suggestedGrade(fx.wegDetail, 1)).toBe(5)
    expect(suggestedGrade(fx.wegDetail, 2)).toBe(6)
    expect(suggestedGrade(fx.wegDetail, 3)).toBe(7)
    expect(suggestedGrade({ ...fx.wegDetail, GRDXRP: 0 }, 3)).toBe(5)
    expect(suggestedGrade({ ...fx.wegDetail, GRDX: null, GRDXRP: null, GRDO: '6a' }, 3)).toBeNull()
  })

  it('supports automatic grades, valid zero roles, explicit empty teams and numbering clears', () => {
    const partner = { ...newPartner('one', 83), role: '0', attempt: true, note: ' Keep ' }
    expect(teamPayload([partner])).toEqual([{ PERSON_ID: 83, ART: 0, STIL: null, VERSUCH: 'T', NOTIZ: ' Keep ' }])
    expect(() => teamPayload([newPartner('empty')])).toThrow(RangeError)
    const baseline = { route: '7', date: '2024-05-17', note: '', gez: '17', team: [partner] }
    expect(ascentPayload('7', baseline.date, '', '', [], baseline, true)).toEqual({ WEG_ID: 7, DATUM: baseline.date, GEZ: null, seilschaft: [] })
  })
})
