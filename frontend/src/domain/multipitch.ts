import type { MslSummarySource, WegDetail, WegMslInput, WegMslRecord } from '../api/types.ts'
import { optionalNumber, textInput } from './edit.ts'

export const ALPINE_ROUTE_TYPE = 10
export const ALPINE_SUMMIT_TYPE = 2
export const AID_GRADES = [0, 1, 2, 3, 4, 5] as const

export interface MslIndicatorLabels {
  pitchesShort: string
  alpineShort: string
  presenceShort: string
  conflictShort: (count: number) => string
}

export interface MslIndicatorModel {
  alpine: boolean
  summary: string | null
  conflict: string | null
}

export function shouldShowMslSection(weg: Pick<WegDetail, 'TYP' | 'msl'>): boolean {
  return weg.TYP === ALPINE_ROUTE_TYPE || weg.msl.status === 'single' || weg.msl.status === 'conflict'
}

export function formatUiaaRef(id: number | null | undefined, text: string | null | undefined): string | null {
  const trimmed = text?.trim()
  if (trimmed) return trimmed
  if (id !== null && id !== undefined) return `#${id}`
  return null
}

export function formatAidGrade(aid: number | null | undefined): string | null {
  if (aid === null || aid === undefined) return null
  return `A${aid}`
}

export function formatMslGrade(
  record: Pick<WegMslRecord, 'GRDXUIAA' | 'GRAD_UIAA_TEXT' | 'GRDXAUIAA' | 'GRAD_OBL_UIAA_TEXT' | 'GRDAUIAA'>,
): string | null {
  const overall = formatUiaaRef(record.GRDXUIAA, record.GRAD_UIAA_TEXT)
  const obligatory = formatUiaaRef(record.GRDXAUIAA, record.GRAD_OBL_UIAA_TEXT)
  const aid = formatAidGrade(record.GRDAUIAA)
  const parens = [obligatory, aid].filter((part): part is string => Boolean(part))
  if (overall && parens.length > 0) return `${overall} (${parens.join(' ')})`
  if (overall) return overall
  if (obligatory && aid) return `(${obligatory} ${aid})`
  if (obligatory) return `(${obligatory})`
  if (aid) return aid
  return null
}

export function formatMslHours(raw: string | null | undefined): string | null {
  const trimmed = raw?.trim()
  return trimmed ? `${trimmed} h` : null
}

export function hasPopulatedMslFields(record: WegMslRecord): boolean {
  return (
    record.NSL != null ||
    record.L != null ||
    Boolean(record.TZ?.trim()) ||
    Boolean(record.TK?.trim()) ||
    Boolean(record.TA?.trim()) ||
    Boolean(record.EINSTUFUNG?.trim()) ||
    record.GRDXUIAA != null ||
    record.GRDXAUIAA != null ||
    record.GRDAUIAA != null ||
    Boolean(record.ZUSTIEG?.trim()) ||
    Boolean(record.EINSTIEG?.trim()) ||
    Boolean(record.ABSTIEG?.trim()) ||
    Boolean(record.SICHERUNG?.trim())
  )
}

export function describeMslIndicator(
  source: MslSummarySource,
  labels: MslIndicatorLabels,
): MslIndicatorModel | null {
  const alpine = source.TYP === ALPINE_ROUTE_TYPE
  const count = source.MSL_COUNT ?? 0
  if (count > 1) {
    return { alpine, summary: null, conflict: labels.conflictShort(count) }
  }
  if (count === 1) {
    const parts: string[] = []
    if (source.MSL_NSL != null) parts.push(`${source.MSL_NSL} ${labels.pitchesShort}`)
    if (source.MSL_L != null) parts.push(`${source.MSL_L} m`)
    return {
      alpine,
      summary: parts.length > 0 ? parts.join(' · ') : labels.presenceShort,
      conflict: null,
    }
  }
  if (alpine) {
    return { alpine: true, summary: null, conflict: null }
  }
  return null
}

export const mslIntFields = ['NSL', 'L', 'GRDXUIAA', 'GRDXAUIAA', 'GRDAUIAA'] as const
export const mslTimeFields = ['TZ', 'TK', 'TA'] as const
export const mslTextFields = ['EINSTUFUNG', 'ZUSTIEG', 'EINSTIEG', 'ABSTIEG', 'SICHERUNG'] as const
export type MslIntField = (typeof mslIntFields)[number]
export type MslTimeField = (typeof mslTimeFields)[number]
export type MslTextField = (typeof mslTextFields)[number]
export type MslField = MslIntField | MslTimeField | MslTextField

export type MslFieldValues = Record<MslField, string>

export interface MslDraftState {
  mode: 'none' | 'edit' | 'remove'
  fields: MslFieldValues
}

export function emptyMslFields(): MslFieldValues {
  return {
    NSL: '',
    L: '',
    TZ: '',
    TK: '',
    TA: '',
    EINSTUFUNG: '',
    GRDXUIAA: '',
    GRDXAUIAA: '',
    GRDAUIAA: '',
    ZUSTIEG: '',
    EINSTIEG: '',
    ABSTIEG: '',
    SICHERUNG: '',
  }
}

export function initialMslDraft(record?: WegMslRecord | null): MslDraftState {
  if (!record) return { mode: 'none', fields: emptyMslFields() }
  return {
    mode: 'edit',
    fields: {
      NSL: textInput(record.NSL),
      L: textInput(record.L),
      TZ: record.TZ ?? '',
      TK: record.TK ?? '',
      TA: record.TA ?? '',
      EINSTUFUNG: record.EINSTUFUNG ?? '',
      GRDXUIAA: textInput(record.GRDXUIAA),
      GRDXAUIAA: textInput(record.GRDXAUIAA),
      GRDAUIAA: textInput(record.GRDAUIAA),
      ZUSTIEG: record.ZUSTIEG ?? '',
      EINSTIEG: record.EINSTIEG ?? '',
      ABSTIEG: record.ABSTIEG ?? '',
      SICHERUNG: record.SICHERUNG ?? '',
    },
  }
}

/**
 * Convert MSL draft + baseline into the nested `WegPayload.msl` value:
 * - `undefined`: omit `msl` (preserve stored data / no MSL write)
 * - `null`: explicitly remove sole existing MSL row
 * - `WegMslInput`: create new row (possibly `{}`) or update only changed subfields
 */
export function buildMslPayload(
  draft: MslDraftState,
  baseline: MslDraftState,
): WegMslInput | null | undefined {
  if (draft.mode === 'none') return undefined
  if (draft.mode === 'remove') return baseline.mode === 'edit' ? null : undefined

  const creating = baseline.mode !== 'edit'
  const result: WegMslInput = {}
  let changed = false

  for (const field of mslIntFields) {
    const current = draft.fields[field]
    if (creating ? current.trim() !== '' : current !== baseline.fields[field]) {
      result[field] = optionalNumber(current, true)
      changed = true
    }
  }
  for (const field of mslTimeFields) {
    const current = draft.fields[field]
    if (creating ? current.trim() !== '' : current !== baseline.fields[field]) {
      result[field] = current.trim() === '' ? null : current.trim()
      changed = true
    }
  }
  for (const field of mslTextFields) {
    const current = draft.fields[field]
    if (creating ? current.trim() !== '' : current !== baseline.fields[field]) {
      result[field] = current.trim() === '' ? null : current
      changed = true
    }
  }

  if (creating) return result
  return changed ? result : undefined
}
