import { describe, expect, it } from 'vitest'
import type { MessageKey } from '../i18n/de.ts'
import { translate } from '../i18n/lang.ts'
import {
  DASH,
  formatCount,
  formatGuidebookSummary,
  formatRouteGradeText,
  gradeLabel,
  orDash,
  originalGradeSuffix,
  personName,
  qualityLabel,
  qualitySymbol,
  splitTags,
  yearOf,
} from './format.ts'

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

describe('qualitySymbol', () => {
  it.each([
    [-2, '--'],
    [-1, '-'],
    [0, '~'],
    [1, '★'],
    [2, '★★'],
    [3, '★★★'],
  ])('maps TB6 QW %i to %s', (qw, expected) => {
    expect(qualitySymbol(qw)).toBe(expected)
  })
  it('shows unknown values as-is and null as a dash', () => {
    expect(qualitySymbol(7)).toBe('7')
    expect(qualitySymbol(null)).toBe(DASH)
    expect(qualitySymbol(undefined)).toBe(DASH)
  })
})

describe('qualityLabel', () => {
  it.each([
    [-2, '-- sehr schlecht', '-- very poor'],
    [-1, '- schlecht', '- poor'],
    [0, '~ normal', '~ average'],
    [1, '★ gut', '★ good'],
    [2, '★★ sehr gut', '★★ very good'],
    [3, '★★★ herausragend', '★★★ outstanding'],
  ])('maps QW %i distinctly in DE and EN', (qw, expectedDe, expectedEn) => {
    expect(qualityLabel(qw, de)).toBe(expectedDe)
    expect(qualityLabel(qw, en)).toBe(expectedEn)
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

describe('formatRouteGradeText & originalGradeSuffix', () => {
  it('combines jump grade and Saxon base grade or renders either standalone', () => {
    expect(formatRouteGradeText({ grdx: 2, gradText: 'II', grdspText: '2' })).toBe('2 / II')
    expect(formatRouteGradeText({ grdx: 0, gradText: null, grdspText: '3' })).toBe('3')
    expect(formatRouteGradeText({ grdx: 9, gradText: 'VIIb', grdspText: null })).toBe('VIIb')
    expect(formatRouteGradeText({ grdx: 0, gradText: null, grdspText: null })).toBeNull()
  })

  it('returns original grade only when non-empty and distinct from primary grade', () => {
    expect(originalGradeSuffix('4-', 'IV')).toBe('4-')
    expect(originalGradeSuffix(' 6 ', 'VI')).toBe('6')
    expect(originalGradeSuffix('IV', 'IV')).toBeNull()
    expect(originalGradeSuffix('   ', 'IV')).toBeNull()
    expect(originalGradeSuffix(null, 'IV')).toBeNull()
  })
})

describe('formatGuidebookSummary', () => {
  it('formats warning, stars/classic, and grade deviations concisely', () => {
    expect(
      formatGuidebookSummary({
        warning: 'T',
        ratingText: '**',
        gradText: 'VIIa',
        gradOuText: 'VIIb',
        gradRpText: 'VIIc',
        grdspText: '1',
      }),
    ).toBe('! · ** · 1 / VIIa (VIIb) RP VIIc')

    expect(
      formatGuidebookSummary({
        warning: 'F',
        ratingText: '° *',
        classic: true,
        classicLabel: 'Klassiker',
        gradText: 'VI',
      }),
    ).toBe('° * (Klassiker) · VI')

    expect(formatGuidebookSummary({ warning: 'F', ratingText: null, gradText: null })).toBeNull()
  })
})
