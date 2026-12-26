import { describe, expect, it } from 'vitest'
import {
  buildTemporalBreadcrumb,
  formatDayLabel,
  formatMonthName,
  formatRoleBreakdown,
  formatWeekdayShort,
  isValidCalendarDate,
  parseTemporalNodeKey,
  parseTemporalParams,
  temporalAncestorKeys,
  temporalNodeKey,
  temporalPath,
} from './temporal.ts'

describe('temporal parsing & validation', () => {
  it('validates leap years and rejects invalid calendar dates', () => {
    expect(isValidCalendarDate(2024, 2, 29)).toBe(true)
    expect(isValidCalendarDate(2025, 2, 29)).toBe(false)
    expect(isValidCalendarDate(2024, 2, 31)).toBe(false)
    expect(isValidCalendarDate(2024, 13, 1)).toBe(false)
    expect(isValidCalendarDate(0, 1, 1)).toBe(false)
  })

  it('parses year, month, and day route params cleanly', () => {
    expect(parseTemporalParams({})).toEqual({ valid: true, selection: undefined })
    expect(parseTemporalParams({ year: '2024' })).toEqual({
      valid: true,
      selection: { level: 'year', year: 2024 },
    })
    expect(parseTemporalParams({ year: '2024', month: '05' })).toEqual({
      valid: true,
      selection: { level: 'month', year: 2024, month: 5 },
    })
    expect(parseTemporalParams({ year: '2024', month: '5', day: '17' })).toEqual({
      valid: true,
      selection: { level: 'day', year: 2024, month: 5, day: 17 },
    })
    expect(parseTemporalParams({ year: 'abc' })).toEqual({ valid: false })
    expect(parseTemporalParams({ year: '2024', month: '13' })).toEqual({ valid: false })
    expect(parseTemporalParams({ year: '2024', month: '02', day: '31' })).toEqual({ valid: false })
  })

  it('round-trips paths, node keys, and ancestor expansion keys', () => {
    const day = { level: 'day' as const, year: 2024, month: 5, day: 7 }
    expect(temporalPath(undefined)).toBe('/begehungen')
    expect(temporalPath({ level: 'year', year: 2024 })).toBe('/begehungen/2024')
    expect(temporalPath({ level: 'month', year: 2024, month: 5 })).toBe('/begehungen/2024/05')
    expect(temporalPath(day)).toBe('/begehungen/2024/05/07')

    expect(temporalNodeKey(day)).toBe('day:2024-05-07')
    expect(parseTemporalNodeKey('year:2024')).toEqual({ level: 'year', year: 2024 })
    expect(parseTemporalNodeKey('month:2024-05')).toEqual({ level: 'month', year: 2024, month: 5 })
    expect(parseTemporalNodeKey('day:2024-05-07')).toEqual(day)
    expect(parseTemporalNodeKey('day:2024-02-31')).toBeUndefined()

    expect(temporalAncestorKeys(undefined)).toEqual([])
    expect(temporalAncestorKeys({ level: 'year', year: 2024 })).toEqual([])
    expect(temporalAncestorKeys({ level: 'month', year: 2024, month: 5 })).toEqual(['year:2024'])
    expect(temporalAncestorKeys(day)).toEqual(['year:2024', 'month:2024-05'])
  })

  it('formats localized month, weekday, day labels and breadcrumbs in DE and EN', () => {
    expect(formatMonthName(5, 'de-DE')).toBe('Mai')
    expect(formatMonthName(5, 'en-US')).toBe('May')
    expect(formatWeekdayShort(0, 'en-US')).toMatch(/Mon/i)
    expect(formatDayLabel(2024, 5, 17, 'de-DE')).toContain('17.05.2024')

    const crumbs = buildTemporalBreadcrumb('All years', { level: 'day', year: 2024, month: 5, day: 17 }, 'en-US')
    expect(crumbs.map((c) => [c.level, c.active])).toEqual([
      ['root', false],
      ['year', false],
      ['month', false],
      ['day', true],
    ])
    expect(crumbs[2]?.label).toBe('May')
  })

  it('formats non-zero role breakdowns cleanly', () => {
    expect(
      formatRoleBreakdown(
        { N_TOTAL: 10, N_LEAD: 6, N_FOLLOW: 2, N_ATTEMPTS: 2, N_OTHER: 0 },
        { lead: 'V', follow: 'N', attempt: 'Vers.', other: 'Fremd' },
      ),
    ).toBe('6 V · 2 N · 2 Vers.')
    expect(
      formatRoleBreakdown(
        { N_TOTAL: 1, N_LEAD: 0, N_FOLLOW: 0, N_ATTEMPTS: 0, N_OTHER: 1 },
        { lead: 'L', follow: 'F', attempt: 'Att.', other: 'Other' },
      ),
    ).toBe('1 Other')
  })
})
