import { describe, expect, it } from 'vitest'
import type { MessageKey } from '../i18n/de.ts'
import { translate } from '../i18n/lang.ts'
import { DASH, formatCount, gradeLabel, orDash, personName, qualityLabel, splitTags, yearOf } from './format.ts'

const de = (key: MessageKey) => translate('de', key)
const en = (key: MessageKey) => translate('en', key)

describe('orDash', () => {
  it.each([null, undefined, '', '   '])('returns a dash for %j', (value) => {
    expect(orDash(value)).toBe(DASH)
  })
  it('keeps values and zero', () => {
    expect(orDash('Rathen')).toBe('Rathen')
    expect(orDash(0)).toBe('0')
  })
})

describe('gradeLabel', () => {
  it('prefers the readable grade text', () => {
    expect(gradeLabel(12, 'VIIb')).toBe('VIIb')
  })
  it('falls back to the numeric index', () => {
    expect(gradeLabel(12, null)).toBe('12')
    expect(gradeLabel(12, '  ')).toBe('12')
  })
  it('returns null when neither is usable', () => {
    expect(gradeLabel(null, null)).toBeNull()
    expect(gradeLabel(undefined, '')).toBeNull()
    expect(gradeLabel(0, null)).toBeNull()
  })
})

describe('qualityLabel', () => {
  it('maps known values in the UI language', () => {
    expect(qualityLabel(2, de)).toBe('★★★★ sehr gut')
    expect(qualityLabel(-2, de)).toBe('★☆☆☆ sehr schlecht')
    expect(qualityLabel(0, de)).toBe('★★★☆ mittel')
    expect(qualityLabel(2, en)).toBe('★★★★ very good')
    expect(qualityLabel(3, en)).toBe('✦ outstanding')
  })
  it('shows unknown values as-is and null as a dash', () => {
    expect(qualityLabel(7, en)).toBe('7')
    expect(qualityLabel(null, en)).toBe(DASH)
    expect(qualityLabel(undefined, de)).toBe(DASH)
  })
})

describe('splitTags', () => {
  it('splits and trims comma-separated tags', () => {
    expect(splitTags('Riss, Kamin ,Wand')).toEqual(['Riss', 'Kamin', 'Wand'])
  })
  it('drops empty entries', () => {
    expect(splitTags('Riss,, ,Kamin')).toEqual(['Riss', 'Kamin'])
  })
  it.each([null, undefined, ''])('returns no tags for %j', (value) => {
    expect(splitTags(value)).toEqual([])
  })
})

describe('personName', () => {
  it('joins first and last name', () => {
    expect(personName('Iven', 'Eissner')).toBe('Iven Eissner')
  })
  it('skips missing parts', () => {
    expect(personName(null, 'Eissner')).toBe('Eissner')
    expect(personName('Iven', ' ')).toBe('Iven')
    expect(personName(null, null)).toBe('')
  })
})

describe('yearOf', () => {
  it('extracts the year', () => {
    expect(yearOf('2024-05-17')).toBe('2024')
  })
  it.each([null, undefined, '', '20'])('returns a dash for %j', (value) => {
    expect(yearOf(value)).toBe(DASH)
  })
})

describe('formatCount', () => {
  it('uses the digit grouping of the locale', () => {
    expect(formatCount(16261, 'de-DE')).toBe('16.261')
    expect(formatCount(2769, 'de-DE')).toBe('2.769')
    expect(formatCount(2769, 'en-US')).toBe('2,769')
    expect(formatCount(42, 'en-US')).toBe('42')
  })
})
