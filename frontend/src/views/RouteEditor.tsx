import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Button } from 'react-aria-components'
import { queries, useSaveHierarchy } from '../api/queries.ts'
import type { WegDetail, WegInput } from '../api/types.ts'
import { EditorActions, EditorChoice, EditorError } from '../components/EditControls.tsx'
import { useEditorGuard } from '../components/EditorGuard.tsx'
import { EditorForm, EditorSection } from '../components/EditorForm.tsx'
import styles from '../components/EditControls.module.css'
import { flagInput, flagValue, optionalNumber, optionalText, textInput } from '../domain/edit.ts'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import { detailPath } from '../domain/hierarchy-edit.ts'
import {
  ALPINE_ROUTE_TYPE,
  ALPINE_SUMMIT_TYPE,
  buildMslPayload,
  initialMslDraft,
  type MslDraftState,
} from '../domain/multipitch.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { MslEditorSection } from './MslEditorSection.tsx'

const numericFields = ['GRDX', 'GRDXOU', 'GRDXRP', 'GRDSP', 'QW', 'SI', 'AUSRICHTUNG', 'TYP', 'STATUS', 'NR', 'EBEG', 'VAR_ZU',
  'W_HEINI', 'GRDX_HEINI', 'GRDXOU_HEINI', 'GRDXRP_HEINI', 'GRDSP_HEINI', 'W_KKF', 'GRDX_KKF', 'GRDXOU_KKF', 'GRDXRP_KKF', 'GRDSP_KKF'] as const
const textFields = ['NAME2', 'GRDO', 'NOTIZ', 'CRUX', 'TIPP', 'BESCHREIBUNG', 'EB_TEXT'] as const
const flagFields = ['B', 'X', 'PRIVAT', 'A_HEINI', 'A_KKF'] as const
const attributes = {
  anforderung: { lookup: 'a', label: 'edit.requirements', text: 'ANFORDERUNG' },
  charakter: { lookup: 'c', label: 'col.charakter', text: 'CHARAKTER' },
  eignung: { lookup: 'e', label: 'weg.suitability', text: 'EIGNUNG' },
  info: { lookup: 'info', label: 'weg.rockInfo', text: 'INFO' },
  lage: { lookup: 'lage', label: 'weg.exposure', text: 'LAGE' },
  neigung: { lookup: 'n', label: 'edit.inclination', text: 'NEIGUNG' },
  sicherung: { lookup: 's', label: 'col.sicherung', text: 'SIART' },
} as const
type NumericField = typeof numericFields[number]
type TextField = typeof textFields[number]
type FlagField = typeof flagFields[number]
type Attribute = keyof typeof attributes
interface Values {
  name: string
  parent: string
  numbers: Record<NumericField, string>
  texts: Record<TextField, string>
  flags: Record<FlagField, boolean>
  attributes: Record<Attribute, number[]>
  msl: MslDraftState
}

function initialValues(detail: WegDetail): Values {
  return {
    name: detail.WEG ?? '',
    parent: String(detail.GIPFEL_ID),
    numbers: Object.fromEntries(numericFields.map((key) => [key, textInput(detail[key])])) as Values['numbers'],
    texts: Object.fromEntries(textFields.map((key) => [key, detail[key] ?? ''])) as Values['texts'],
    flags: Object.fromEntries(flagFields.map((key) => [key, flagInput(detail[key])])) as Values['flags'],
    attributes: Object.fromEntries((Object.keys(attributes) as Attribute[]).map((key) => [key, [...new Set(detail[key].flatMap((item) => item.ID == null ? [] : [item.ID]))]])) as Values['attributes'],
    msl: initialMslDraft(detail.msl.status === 'single' ? detail.msl.records[0] : null),
  }
}

function routePayload(values: Values, initial: Values): WegInput {
  const result: WegInput = { WEG: values.name.trim(), GIPFEL_ID: optionalNumber(values.parent, true) ?? 0 }
  for (const field of numericFields) if (values.numbers[field] !== initial.numbers[field]) result[field] = optionalNumber(values.numbers[field], true)
  for (const field of textFields) if (values.texts[field] !== initial.texts[field]) result[field] = optionalText(values.texts[field])
  for (const field of flagFields) if (values.flags[field] !== initial.flags[field]) result[field] = flagValue(values.flags[field])
  for (const field of Object.keys(attributes) as Attribute[]) if (JSON.stringify(values.attributes[field]) !== JSON.stringify(initial.attributes[field])) result[field] = values.attributes[field]
  const msl = buildMslPayload(values.msl, initial.msl)
  if (msl !== undefined) result.msl = msl
  return result
}

function lookupText(row: object, field: string, id: number): string {
  const value: unknown = Object.entries(row).find(([key]) => key === field)?.[1]
  return typeof value === 'string' && value !== '' ? value : `#${id}`
}

function lookupOptions(data: { ID: number }[] | undefined, field: string) {
  return (data ?? []).map((row) => ({ id: row.ID, label: lookupText(row, field, row.ID) }))
}

function AttributeChoices({ kind, original, selected, onChange }: { kind: Attribute; original: WegDetail[Attribute]; selected: number[]; onChange: (ids: number[]) => void }) {
  const { t } = useI18n()
  const config = attributes[kind]
  const lookup = useQuery(queries.editLookup(config.lookup))
  const missingIds = original.some((item) => item.ID == null)
  const options = new Map<number, string>()
  for (const item of lookup.data ?? []) options.set(item.ID, lookupText(item, config.text, item.ID))
  for (const item of original) if (item.ID != null && !options.has(item.ID)) options.set(item.ID, lookupText(item, config.text, item.ID))
  return <fieldset className={styles.form} disabled={missingIds}><legend>{t(config.label)}</legend>
    {missingIds ? <p>{t('edit.attributeIdsUnavailable')} {original.map((item) => lookupText(item, config.text, item.ID ?? 0)).join(', ')}</p> : null}
    <div className={styles.choices}>{[...options].map(([id, label]) => <label key={id}><input type="checkbox" checked={selected.includes(id)} onChange={(e) => onChange(e.target.checked ? [...selected, id] : selected.filter((value) => value !== id))} /> {label}</label>)}</div>
    {lookup.isError ? <EditorError error={lookup.error} /> : null}
  </fieldset>
}

export function RouteEditor({ detail, onCancel, onSaved }: { detail: WegDetail; onCancel: () => void; onSaved: (path: HierarchyPathSource, moved: boolean) => void }) {
  const { t } = useI18n()
  const qc = useQueryClient()
  const save = useSaveHierarchy()
  const [baseline] = useState(() => initialValues(detail))
  const [values, setValues] = useState(baseline)
  const [area, setArea] = useState(textInput(detail.GEBIET_ID))
  const [page, setPage] = useState(1)
  const [error, setError] = useState<unknown>(null)
  const guard = useEditorGuard(JSON.stringify(values) !== JSON.stringify(baseline), save.isPending)
  const areas = useQuery(queries.gebiete())
  const summits = useQuery(queries.gipfel({ gebiet_id: area === '' ? undefined : Number(area), page, page_size: 50 }))
  const selectedSummitId = values.parent === '' ? null : Number(values.parent)
  const summitDetail = useQuery({
    ...queries.gipfelDetail(selectedSummitId ?? 0),
    enabled: selectedSummitId !== null && Number.isFinite(selectedSummitId) && selectedSummitId > 0,
  })
  const isAlpineSummit = summitDetail.data?.TYP === ALPINE_SUMMIT_TYPE
  const grades = useQuery(queries.grades())
  const types = useQuery(queries.wegetypen())
  const quality = useQuery(queries.editLookup('q'))
  const protection = useQuery(queries.editLookup('si'))
  const jump = useQuery(queries.editLookup('grdsprung'))
  const aspect = useQuery(queries.editLookup('ausrichtung'))
  const status = useQuery(queries.editLookup('status'))
  const heini = useQuery(queries.editLookup('wertungheini'))
  const kkf = useQuery(queries.editLookup('wertungkkf'))
  const number = (field: NumericField, value: string) => setValues((old) => ({ ...old, numbers: { ...old.numbers, [field]: value } }))
  const text = (field: TextField, value: string) => setValues((old) => ({ ...old, texts: { ...old.texts, [field]: value } }))
  const flag = (field: FlagField, value: boolean) => setValues((old) => ({ ...old, flags: { ...old.flags, [field]: value } }))
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    if (!values.name.trim()) { setError(new Error(t('edit.requiredName'))); return }
    try {
      const result = await save.mutateAsync({ entity: 'weg', id: detail.ID, payload: routePayload(values, baseline) })
      qc.setQueryData(['wege', 'detail', result.ID], result)
      guard.acceptChanges()
      onSaved(detailPath('weg', result), values.parent !== baseline.parent)
    } catch (failure) { setError(failure) }
  }
  const gradeOptions = (grades.data ?? []).map((row) => ({ id: row.GRDX, label: row.GRDR ?? `#${row.GRDX}` }))
  const summitOptions = (summits.data?.items ?? []).map((row) => ({ id: row.ID, label: row.GIPFEL }))
  if (values.parent === String(detail.GIPFEL_ID) && !summitOptions.some((row) => row.id === detail.GIPFEL_ID)) summitOptions.push({ id: detail.GIPFEL_ID, label: detail.GIPFEL ?? `#${detail.GIPFEL_ID}` })
  const jumpOptions = lookupOptions(jump.data, 'TEXT')
  const guidebook = (book: 'HEINI' | 'KKF') => <fieldset className={styles.form}>
    <legend>{t(book === 'HEINI' ? 'weg.guidebookHeini' : 'weg.guidebookKkf')}</legend>
    <label><input type="checkbox" checked={values.flags[`A_${book}`]} onChange={(e) => flag(`A_${book}`, e.target.checked)} /> {t('edit.guideWarning')}</label>
    <EditorChoice label={t('edit.guideRating')} value={values.numbers[`W_${book}`]} options={book === 'HEINI' ? lookupOptions(heini.data, 'WHEINI') : lookupOptions(kkf.data, 'WKKF')} onChange={(value) => number(`W_${book}`, value)} />
    <EditorChoice label={t('edit.baseGrade')} value={values.numbers[`GRDX_${book}`]} options={gradeOptions} onChange={(value) => number(`GRDX_${book}`, value)} />
    <EditorChoice label={t('weg.withoutSupport')} value={values.numbers[`GRDXOU_${book}`]} options={gradeOptions} onChange={(value) => number(`GRDXOU_${book}`, value)} />
    <EditorChoice label={t('weg.redpoint')} value={values.numbers[`GRDXRP_${book}`]} options={gradeOptions} onChange={(value) => number(`GRDXRP_${book}`, value)} />
    <EditorChoice label={t('weg.jumpGrade')} value={values.numbers[`GRDSP_${book}`]} options={jumpOptions} onChange={(value) => number(`GRDSP_${book}`, value)} />
  </fieldset>
  return <EditorForm onSubmit={(event) => { void submit(event) }}>
    <fieldset className={styles.form} disabled={save.isPending}>
      <label className={styles.field}>{t('edit.name')}<input required value={values.name} onChange={(e) => setValues((old) => ({ ...old, name: e.target.value }))} /></label>
      <EditorChoice label={t('gebiet.title')} value={area} options={(areas.data ?? []).map((row) => ({ id: row.ID, label: row.GEBIET }))} onChange={(value) => { setArea(value); setPage(1); setValues((old) => ({ ...old, parent: '' })) }} />
      <EditorChoice label={t('gipfel.title')} required value={values.parent} options={summitOptions} onChange={(value) => setValues((old) => ({ ...old, parent: value }))} />
      {summits.data && summits.data.total > 50 ? <div className={styles.actions}>
        <Button type="button" className={styles.button} isDisabled={page <= 1} onPress={() => setPage(page - 1)}>{t('pager.prev')}</Button>
        <output>{t('edit.choicePage', { page, count: Math.ceil(summits.data.total / 50) })}</output>
        <Button type="button" className={styles.button} isDisabled={page * 50 >= summits.data.total} onPress={() => setPage(page + 1)}>{t('pager.next')}</Button>
      </div> : null}
      <EditorError error={summits.error} />
      <label className={styles.field}>{t('detail.altName')}<input value={values.texts.NAME2} onChange={(e) => text('NAME2', e.target.value)} /></label>
      <EditorChoice label={t('edit.baseGrade')} value={values.numbers.GRDX} options={gradeOptions} onChange={(value) => number('GRDX', value)} />
      <EditorChoice label={t('weg.withoutSupport')} value={values.numbers.GRDXOU} options={gradeOptions} onChange={(value) => number('GRDXOU', value)} />
      <EditorChoice label={t('weg.redpoint')} value={values.numbers.GRDXRP} options={gradeOptions} onChange={(value) => number('GRDXRP', value)} />
      <EditorChoice label={t('weg.jumpGrade')} value={values.numbers.GRDSP} options={jumpOptions} onChange={(value) => number('GRDSP', value)} />
      <label className={styles.field}>{t('weg.originalGrade')}<input value={values.texts.GRDO} onChange={(e) => text('GRDO', e.target.value)} /></label>
      <EditorChoice label={t('col.quality')} value={values.numbers.QW} options={lookupOptions(quality.data, 'Q')} onChange={(value) => number('QW', value)} />
      <EditorChoice label={t('weg.protectionRating')} value={values.numbers.SI} options={lookupOptions(protection.data, 'AKZ')} onChange={(value) => number('SI', value)} />
      <label className={styles.field}>{t('weg.note')}<textarea value={values.texts.NOTIZ} onChange={(e) => text('NOTIZ', e.target.value)} /></label>
      <EditorChoice label={t('col.typ')} value={values.numbers.TYP} options={(Array.isArray(types.data) ? types.data : []).map((row) => ({ id: row.ID, label: row.WEGTYP ?? `#${row.ID}` }))} onChange={(value) => number('TYP', value)} />
      <MslEditorSection
        status={detail.msl.status}
        draft={values.msl}
        baselineMode={baseline.msl.mode}
        isAlpineSummit={isAlpineSummit}
        defaultOpen={
          detail.msl.status === 'single' ||
          detail.msl.status === 'conflict' ||
          values.numbers.TYP === String(ALPINE_ROUTE_TYPE) ||
          isAlpineSummit
        }
        onChange={(msl) => setValues((old) => ({ ...old, msl }))}
      />
      <EditorSection title={t('edit.advanced')}><div className={styles.form}>
        <EditorChoice label={t('weg.aspect')} value={values.numbers.AUSRICHTUNG} options={lookupOptions(aspect.data, 'HR')} onChange={(value) => number('AUSRICHTUNG', value)} />
        <EditorChoice label={t('detail.closure')} value={values.numbers.STATUS} options={lookupOptions(status.data, 'STATUS')} onChange={(value) => number('STATUS', value)} />
        <label><input type="checkbox" checked={values.flags.B} onChange={(e) => flag('B', e.target.checked)} /> {t('weg.flagNotable')}</label>
        <label><input type="checkbox" checked={values.flags.X} onChange={(e) => flag('X', e.target.checked)} /> {t('weg.flagMarked')}</label>
        <label><input type="checkbox" checked={values.flags.PRIVAT} onChange={(e) => flag('PRIVAT', e.target.checked)} /> {t('weg.flagPrivate')}</label>
        <label className={styles.field}>{t('weg.guidebookNumber')}<input type="number" value={values.numbers.NR} onChange={(e) => number('NR', e.target.value)} /></label>
        <label className={styles.field}>{t('weg.firstAscent')}<input value={values.texts.EB_TEXT} onChange={(e) => text('EB_TEXT', e.target.value)} /></label>
        <label className={styles.field}>EBEG<input type="number" value={values.numbers.EBEG} onChange={(e) => number('EBEG', e.target.value)} /></label>
        <label className={styles.field}>{t('edit.variantId')}<input type="number" value={values.numbers.VAR_ZU} onChange={(e) => number('VAR_ZU', e.target.value)} /></label>
        {guidebook('HEINI')}{guidebook('KKF')}
      </div></EditorSection>
      <EditorSection title={t('weg.description')}>
        <label className={styles.field}>{t('weg.description')}<textarea value={values.texts.BESCHREIBUNG} onChange={(e) => text('BESCHREIBUNG', e.target.value)} /></label>
        <label className={styles.field}>{t('weg.crux')}<textarea value={values.texts.CRUX} onChange={(e) => text('CRUX', e.target.value)} /></label>
        <label className={styles.field}>{t('weg.tip')}<textarea value={values.texts.TIPP} onChange={(e) => text('TIPP', e.target.value)} /></label>
      </EditorSection>
      <EditorSection title={t('edit.attributes')}>
      {(Object.keys(attributes) as Attribute[]).map((kind) => <AttributeChoices key={kind} kind={kind} original={detail[kind]} selected={values.attributes[kind]} onChange={(ids) => setValues((old) => ({ ...old, attributes: { ...old.attributes, [kind]: ids } }))} />)}
      </EditorSection>
    </fieldset>
    <EditorError error={error} />
    <EditorActions isPending={save.isPending} onCancel={onCancel} />
  </EditorForm>
}
