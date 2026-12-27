import { describe, expect, it } from 'vitest'
import { flagInput, flagValue, optionalNumber, optionalText, recurringDateInput, recurringDayNumber, textInput } from './edit.ts'

describe('edit value conversion', () => {
  it('distinguishes empty values from zero and trims optional text', () => {
    expect(optionalText('  ')).toBeNull()
    expect(optionalText(' note ')).toBe('note')
    expect(optionalNumber('')).toBeNull()
    expect(optionalNumber('0', true)).toBe(0)
    expect(optionalNumber('-2', true)).toBe(-2)
    expect(optionalNumber('50.25')).toBe(50.25)
    expect(textInput(0)).toBe('0')
    expect(textInput(null)).toBe('')
    expect(textInput(undefined)).toBe('')
  })

  it.each(['NaN', 'Infinity', 'bad', '1.5', '9007199254740992'])('rejects invalid or unsafe integer %s', (value) => {
    expect(() => optionalNumber(value, true)).toThrow(RangeError)
  })

  it('maps flags without interpreting non-T values as checked', () => {
    expect(flagValue(true)).toBe('T')
    expect(flagValue(false)).toBe('F')
    expect(flagInput('T')).toBe(true)
    expect(flagInput('F')).toBe(false)
    expect(flagInput(null)).toBe(false)
  })

  it('round-trips every recurring non-leap date without inventing a year', () => {
    for (let ordinal = 1; ordinal <= 365; ordinal++) {
      const input = recurringDateInput(ordinal)
      expect(recurringDayNumber(input.day, input.month)).toBe(ordinal)
    }
    expect(recurringDateInput(46)).toEqual({ day: '15', month: '2' })
    expect(recurringDateInput(0)).toEqual({ day: '', month: '' })
    expect(recurringDateInput(366)).toEqual({ day: '', month: '' })
    expect(recurringDayNumber('', '')).toBeNull()
  })

  it.each([['29', '2'], ['31', '4'], ['', '2'], ['1', '13']])('rejects invalid recurring date %s/%s', (day, month) => {
    expect(() => recurringDayNumber(day, month)).toThrow(RangeError)
  })
})
