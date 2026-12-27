import { describe, expect, it } from 'vitest'
import { formatRecurringDay, formatRecurringInterval } from './format.ts'

describe('recurring seasonal bounds', () => {
  it.each([
    [1, '1. Januar'], [59, '28. Februar'], [60, '1. März'], [365, '31. Dezember'],
  ])('formats day %s without leap-year drift or a year', (day, expected) => {
    expect(formatRecurringDay(day, 'de-DE')).toBe(expected)
  })

  it.each([undefined, null, 0, -1, 366, 1.5, Number.NaN, Number.POSITIVE_INFINITY])('ignores invalid day %s', (day) => {
    expect(formatRecurringDay(day, 'de-DE')).toBeNull()
  })

  it.each([
    ['de-DE', { from: 'ab', to: 'bis' }, '15. Februar – 30. Mai', '15. Februar – 14. Februar', 'ab 15. Februar', 'bis 30. Mai'],
    ['en-US', { from: 'from', to: 'until' }, 'February 15 – May 30', 'February 15 – February 14', 'from February 15', 'until May 30'],
  ] as const)('formats full, wrap-around, partial and absent ranges in %s', (locale, labels, full, wrap, from, to) => {
    expect(formatRecurringInterval(46, 150, locale, labels)).toBe(full)
    expect(formatRecurringInterval(46, 45, locale, labels)).toBe(wrap)
    expect(formatRecurringInterval(46, 0, locale, labels)).toBe(from)
    expect(formatRecurringInterval(366, 150, locale, labels)).toBe(to)
    expect(formatRecurringInterval(null, undefined, locale, labels)).toBeNull()
  })
})
