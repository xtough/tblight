import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { queries, useSaveHierarchy } from '../api/queries.ts'
import type { GebietDetail, GruppeDetail, HierarchySaveRequest, LandDetail, RegionDetail } from '../api/types.ts'
import { EditorActions, EditorError } from '../components/EditControls.tsx'
import styles from '../components/EditControls.module.css'
import { flagInput, flagValue, optionalNumber, optionalText, textInput } from '../domain/edit.ts'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import { detailPath } from '../domain/hierarchy-edit.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

export type UpperEditRequest =
  | { entity: 'land'; detail: LandDetail }
  | { entity: 'region'; detail: RegionDetail }
  | { entity: 'gebiet'; detail: GebietDetail }
  | { entity: 'gruppe'; detail: GruppeDetail }

interface Values { name: string; code: string; typical: boolean; parent: string; alt: string; note: string; notable: boolean; rock: string; scale: string; quality: string; children: string }
function initialValues(request: UpperEditRequest): Values {
  const empty = { name: '', code: '', typical: false, parent: '', alt: '', note: '', notable: false, rock: '', scale: '', quality: '', children: '' }
  switch (request.entity) {
    case 'land': return { ...empty, name: request.detail.LAND, code: request.detail.NKZ ?? '', typical: flagInput(request.detail.TYPISCH) }
    case 'region': return { ...empty, name: request.detail.REGION, parent: textInput(request.detail.LAND_ID), alt: request.detail.NAME2 ?? '', note: request.detail.NOTIZ ?? '', notable: flagInput(request.detail.B) }
    case 'gebiet': return { ...empty, name: request.detail.GEBIET, parent: textInput(request.detail.REGION_ID), alt: request.detail.NAME2 ?? '', note: request.detail.NOTIZ ?? '', notable: flagInput(request.detail.B), rock: textInput(request.detail.GESTEIN_ID), scale: textInput(request.detail.SKALA_ID), quality: textInput(request.detail.Q) }
    case 'gruppe': return { ...empty, name: request.detail.GRUPPE, parent: textInput(request.detail.GEBIET_ID), note: request.detail.NOTIZ ?? '', notable: flagInput(request.detail.B), quality: textInput(request.detail.QGR), children: textInput(request.detail.KINDFGR) }
  }
}

function payload(request: UpperEditRequest, values: Values, initial: Values): HierarchySaveRequest {
  const id = request.detail.ID
  const common = {
    ...(values.alt !== initial.alt ? { NAME2: optionalText(values.alt) } : {}),
    ...(values.note !== initial.note ? { NOTIZ: optionalText(values.note) } : {}),
    ...(values.notable !== initial.notable ? { B: flagValue(values.notable) } : {}),
  }
  switch (request.entity) {
    case 'land': return { entity: 'land', id, payload: { LAND: values.name.trim(), NKZ: values.code.trim(), ...(values.typical !== initial.typical ? { TYPISCH: flagValue(values.typical) } : {}) } }
    case 'region': return { entity: 'region', id, payload: { REGION: values.name.trim(), ...common, ...(values.parent !== initial.parent ? { LAND_ID: optionalNumber(values.parent, true) } : {}) } }
    case 'gebiet': return { entity: 'gebiet', id, payload: { GEBIET: values.name.trim(), REGION_ID: optionalNumber(values.parent, true) ?? request.detail.REGION_ID ?? 0, ...common,
      ...(values.rock !== initial.rock ? { GESTEIN: optionalNumber(values.rock, true) } : {}),
      ...(values.scale !== initial.scale ? { SKALA: optionalNumber(values.scale, true) } : {}),
      ...(values.quality !== initial.quality ? { Q: optionalNumber(values.quality, true) } : {}) } }
    case 'gruppe': return { entity: 'gruppe', id, payload: { GRUPPE: values.name.trim(), GEBIET_ID: optionalNumber(values.parent, true) ?? request.detail.GEBIET_ID ?? 0, ...common,
      ...(values.quality !== initial.quality ? { QGR: optionalNumber(values.quality, true) } : {}),
      ...(values.children !== initial.children ? { KINDFGR: optionalNumber(values.children, true) } : {}) } }
  }
}

function Choice({ label, value, options, onChange, required = false }: { label: string; value: string; options: { id: number; label: string }[]; onChange: (value: string) => void; required?: boolean }) {
  const { t } = useI18n()
  return <label className={styles.field}>{label}<select required={required} value={value} onChange={(e) => onChange(e.target.value)}>
    <option value="">{t('edit.none')}</option>
    {value !== '' && !options.some((option) => String(option.id) === value) ? <option value={value}>#{value}</option> : null}
    {options.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
  </select></label>
}

export function UpperHierarchyEditor({ request, onCancel, onSaved }: { request: UpperEditRequest; onCancel: () => void; onSaved: (path: HierarchyPathSource, moved: boolean) => void }) {
  const { t } = useI18n()
  const qc = useQueryClient()
  const save = useSaveHierarchy()
  const [baseline] = useState(() => initialValues(request))
  const [values, setValues] = useState(baseline)
  const [error, setError] = useState<unknown>(null)
  const countries = useQuery({ ...queries.laender(), enabled: request.entity === 'region' })
  const regions = useQuery({ ...queries.regionen(), enabled: request.entity === 'gebiet' })
  const areas = useQuery({ ...queries.gebiete(), enabled: request.entity === 'gruppe' })
  const rocks = useQuery({ ...queries.editLookup('gesteine'), enabled: request.entity === 'gebiet' })
  const scales = useQuery({ ...queries.editLookup('skalen'), enabled: request.entity === 'gebiet' })
  const qualities = useQuery({ ...queries.editLookup('q'), enabled: request.entity === 'gebiet' || request.entity === 'gruppe' })
  const change = <K extends keyof Values>(key: K, value: Values[K]) => setValues((previous) => ({ ...previous, [key]: value }))
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    if (!values.name.trim()) { setError(new Error(t('edit.requiredName'))); return }
    try {
      const result = await save.mutateAsync(payload(request, values, baseline))
      const key = { land: 'laender', region: 'regionen', gebiet: 'gebiete', gruppe: 'gipfelgruppen' }[request.entity]
      qc.setQueryData([key, 'detail', result.ID], result)
      onSaved(detailPath(request.entity, result), request.entity !== 'land' && values.parent !== baseline.parent)
    } catch (failure) { setError(failure) }
  }
  const parentOptions = request.entity === 'region' ? (countries.data ?? []).map((row) => ({ id: row.ID, label: row.LAND }))
    : request.entity === 'gebiet' ? (regions.data ?? []).map((row) => ({ id: row.ID, label: row.REGION }))
      : (areas.data ?? []).map((row) => ({ id: row.ID, label: row.GEBIET }))
  const ratingOptions = (qualities.data ?? []).map((row) => ({ id: row.ID, label: 'Q' in row ? row.Q ?? String(row.ID) : String(row.ID) }))
  return <form className={styles.form} onSubmit={(event) => { void submit(event) }}>
    <fieldset className={styles.form} disabled={save.isPending}>
      <label className={styles.field}>{t('edit.name')}<input required value={values.name} onChange={(e) => change('name', e.target.value)} /></label>
      {request.entity === 'land' ? <>
        <label className={styles.field}>{t('detail.countryCode')}<input required value={values.code} onChange={(e) => change('code', e.target.value)} /></label>
        <label><input type="checkbox" checked={values.typical} onChange={(e) => change('typical', e.target.checked)} /> {t('edit.typical')}</label>
      </> : <>
        <Choice label={t(request.entity === 'region' ? 'land.title' : request.entity === 'gebiet' ? 'region.title' : 'gebiet.title')} value={values.parent} required={request.entity !== 'region'} options={parentOptions} onChange={(value) => change('parent', value)} />
        {request.entity !== 'gruppe' ? <label className={styles.field}>{t('detail.altName')}<input value={values.alt} onChange={(e) => change('alt', e.target.value)} /></label> : null}
        {request.entity === 'gebiet' ? <>
          <Choice label={t('detail.rockType')} value={values.rock} options={(rocks.data ?? []).map((row) => ({ id: row.ID, label: 'GESTEIN' in row ? row.GESTEIN ?? String(row.ID) : String(row.ID) }))} onChange={(value) => change('rock', value)} />
          <Choice label={t('detail.scale')} value={values.scale} options={(scales.data ?? []).map((row) => ({ id: row.ID, label: 'SKALA' in row ? row.SKALA ?? String(row.ID) : String(row.ID) }))} onChange={(value) => change('scale', value)} />
        </> : null}
        {request.entity === 'gebiet' || request.entity === 'gruppe' ? <Choice label={t('col.quality')} value={values.quality} options={ratingOptions} onChange={(value) => change('quality', value)} /> : null}
        {request.entity === 'gruppe' ? <>
          <Choice label={t('detail.childFriendly')} value={values.children} options={ratingOptions} onChange={(value) => change('children', value)} />
          {values.parent !== baseline.parent && request.detail.N_GIPFEL > 0 ? <p>{t('edit.groupMove', { count: request.detail.N_GIPFEL })}</p> : null}
        </> : null}
        <label><input type="checkbox" checked={values.notable} onChange={(e) => change('notable', e.target.checked)} /> {t('weg.flagNotable')}</label>
        <label className={styles.field}>{t('detail.note')}<textarea value={values.note} onChange={(e) => change('note', e.target.value)} /></label>
      </>}
    </fieldset>
    <EditorError error={error} />
    <EditorActions isPending={save.isPending} onCancel={onCancel} />
  </form>
}
