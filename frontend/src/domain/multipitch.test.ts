import { describe, expect, it } from 'vitest'
import { formatRouteGradeText, originalGradeSuffix } from './format.ts'
import {
  describeMslIndicator,
  formatAidGrade,
  formatMslGrade,
  formatMslHours,
  hasPopulatedMslFields,
  shouldShowMslSection,
} from './multipitch.ts'

const deLabels = {
  pitchesShort: 'SL',
  alpineShort: 'Alpin',
  presenceShort: 'MSL',
  conflictShort: (count: number) => `MSL-Konflikt (${count})`,
}

const enLabels = {
  pitchesShort: 'p',
  alpineShort: 'Alpine',
  presenceShort: 'Multi-pitch',
  conflictShort: (count: number) => `MSL conflict (${count})`,
}

describe('multipitch formatting and indicators', () => {
  it('formats UIAA, obligatory, A0 aid grade, and unknown references losslessly', () => {
    expect(
      formatMslGrade({
        GRDXUIAA: 15,
        GRAD_UIAA_TEXT: 'VII-',
        GRDXAUIAA: 13,
        GRAD_OBL_UIAA_TEXT: 'VI',
        GRDAUIAA: 0,
      }),
    ).toBe('VII- (VI A0)')
    expect(
      formatMslGrade({
        GRDXUIAA: 14,
        GRAD_UIAA_TEXT: 'VI+',
        GRDXAUIAA: 10,
        GRAD_OBL_UIAA_TEXT: 'V',
        GRDAUIAA: 0,
      }),
    ).toBe('VI+ (V A0)')
    expect(
      formatMslGrade({
        GRDXUIAA: 999,
        GRAD_UIAA_TEXT: null,
        GRDXAUIAA: 888,
        GRAD_OBL_UIAA_TEXT: null,
        GRDAUIAA: 0,
      }),
    ).toBe('#999 (#888 A0)')
    expect(formatMslGrade({ GRDXUIAA: 16, GRAD_UIAA_TEXT: 'VII', GRDAUIAA: null })).toBe('VII')
    expect(formatMslGrade({ GRDAUIAA: 0 })).toBe('A0')
    expect(formatMslGrade({})).toBeNull()
    expect(formatAidGrade(0)).toBe('A0')
    expect(formatAidGrade(5)).toBe('A5')
    expect(formatAidGrade(null)).toBeNull()
  })

  it('preserves stored time text unchanged with explicit hours unit', () => {
    expect(formatMslHours('0,25')).toBe('0,25 h')
    expect(formatMslHours('1.5')).toBe('1.5 h')
    expect(formatMslHours('   ')).toBeNull()
    expect(formatMslHours(null)).toBeNull()
  })

  it('describes indicators for sport MP, alpine-only, sparse, duplicate, and ordinary routes', () => {
    expect(describeMslIndicator({ TYP: 0, MSL_COUNT: 0, MSL_NSL: null, MSL_L: null }, deLabels)).toBeNull()
    expect(describeMslIndicator({ TYP: 0, MSL_COUNT: null, MSL_NSL: null, MSL_L: null }, deLabels)).toBeNull()

    // Sport multi-pitch (TYP=0 with MSL)
    expect(describeMslIndicator({ TYP: 0, MSL_COUNT: 1, MSL_NSL: 11, MSL_L: 400 }, deLabels)).toEqual({
      alpine: false,
      summary: '11 SL · 400 m',
      conflict: null,
    })
    expect(describeMslIndicator({ TYP: 0, MSL_COUNT: 1, MSL_NSL: 11, MSL_L: 400 }, enLabels)).toEqual({
      alpine: false,
      summary: '11 p · 400 m',
      conflict: null,
    })

    // Type-only alpine route without MSL
    expect(describeMslIndicator({ TYP: 10, MSL_COUNT: 0, MSL_NSL: null, MSL_L: null }, deLabels)).toEqual({
      alpine: true,
      summary: null,
      conflict: null,
    })

    // Empty/sparse MSL record stays identifiable
    expect(describeMslIndicator({ TYP: 0, MSL_COUNT: 1, MSL_NSL: null, MSL_L: null }, enLabels)).toEqual({
      alpine: false,
      summary: 'Multi-pitch',
      conflict: null,
    })

    // Duplicate conflict shows count and never pitch/length totals
    expect(describeMslIndicator({ TYP: 10, MSL_COUNT: 2, MSL_NSL: null, MSL_L: null }, deLabels)).toEqual({
      alpine: true,
      summary: null,
      conflict: 'MSL-Konflikt (2)',
    })
  })

  it('evaluates section visibility and populated record fields independently of summit type', () => {
    expect(shouldShowMslSection({ TYP: 0, msl: { status: 'absent', records: [] } })).toBe(false)
    expect(shouldShowMslSection({ TYP: 0, msl: { status: 'unavailable', records: [] } })).toBe(false)
    expect(shouldShowMslSection({ TYP: 10, msl: { status: 'absent', records: [] } })).toBe(true)
    expect(shouldShowMslSection({ TYP: 0, msl: { status: 'single', records: [] } })).toBe(true)
    expect(shouldShowMslSection({ TYP: 0, msl: { status: 'conflict', records: [] } })).toBe(true)

    expect(hasPopulatedMslFields({ WEG_ID: 1 })).toBe(false)
    expect(hasPopulatedMslFields({ WEG_ID: 1, GRDAUIAA: 0 })).toBe(true)
  })

  it('leaves Saxon and original grade formatting unchanged', () => {
    expect(formatRouteGradeText({ grdx: 5, gradText: 'IV', grdspText: '2' })).toBe('2 / IV')
    expect(originalGradeSuffix('4-', 'IV')).toBe('4-')
    expect(originalGradeSuffix('IV', 'IV')).toBeNull()
  })
})
