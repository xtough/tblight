import { useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useState, type FormEvent } from 'react'
import { Button } from 'react-aria-components'
import { queries, useSaveHierarchy } from '../api/queries.ts'
import type { GipfelDetail, GipfelInput, GruppeLookup } from '../api/types.ts'
import { EditorActions, EditorChoice, EditorError } from '../components/EditControls.tsx'
import { useEditorGuard } from '../components/EditorGuard.tsx'
import { EditorForm, EditorSection, rejectEditorField } from '../components/EditorForm.tsx'
import styles from '../components/EditControls.module.css'
import type { DraftCoords } from '../components/MapCanvas.tsx'
import {
  formatWgs84,
  formatWgs84OrEmpty,
  parseCoordinates,
  type CoordinateParseErrorCode,
} from '../domain/coordinates.ts'
import { flagInput, flagValue, optionalNumber, optionalText, recurringDateInput, recurringDayNumber, textInput } from '../domain/edit.ts'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import { detailPath } from '../domain/hierarchy-edit.ts'
import type { MessageKey } from '../i18n/de.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import type { MapPickSession } from './SummitMapView.tsx'

const MapCoordinatePickerModal = lazy(() => import('../components/MapCoordinatePickerModal.tsx'))

const COORD_ERROR_KEY: Record<CoordinateParseErrorCode, MessageKey> = {
  invalid_format: 'coords.errorFormat',
  ambiguous_commas: 'coords.errorCommas',
  contradictory_sign: 'coords.errorSign',
  duplicate_axis: 'coords.errorAxis',
  minutes_out_of_range: 'coords.errorMinutes',
  seconds_out_of_range: 'coords.errorSeconds',
  latitude_out_of_range: 'coords.errorLatRange',
  longitude_out_of_range: 'coords.errorLonRange',
}

function initialValues(detail: GipfelDetail) {
  return {
    name: detail.GIPFEL,
    area: textInput(detail.GEBIET_ID),
    group: textInput(detail.GRUPPE_ID),
    alt: detail.NAME2 ?? '',
    height: textInput(detail.H),
    coordinates: formatWgs84OrEmpty(detail.GPS_B, detail.GPS_L),
    type: textInput(detail.TYP),
    quality: textInput(detail.QG),
    children: textInput(detail.KINDF),
    notable: flagInput(detail.B),
    marked: flagInput(detail.X),
    private: flagInput(detail.PRIVAT),
    status: textInput(detail.STATUS),
    start: recurringDateInput(detail.SPERRDATAB),
    end: recurringDateInput(detail.SPERRDATBIS),
    startCleared: false,
    endCleared: false,
    note: detail.NOTIZ ?? '',
  }
}
type Values = ReturnType<typeof initialValues>

function summitPayload(values: Values, initial: Values): GipfelInput {
  const result: GipfelInput = { GIPFEL: values.name.trim(), GEBIET_ID: optionalNumber(values.area, true) ?? 0 }
  for (const [key, field] of [['group', 'GRUPPE_ID'], ['height', 'H'], ['type', 'TYP'], ['quality', 'QG'], ['children', 'KINDF'], ['status', 'STATUS']] as const) {
    if (values[key] !== initial[key]) result[field] = optionalNumber(values[key], true)
  }
  if (values.coordinates !== initial.coordinates) {
    const parsed = parseCoordinates(values.coordinates)
    if (parsed.status === 'empty') {
      result.GPS_B = null
      result.GPS_L = null
    } else if (parsed.status === 'valid') {
      result.GPS_B = parsed.lat
      result.GPS_L = parsed.lon
    }
  }
  for (const [key, field] of [['alt', 'NAME2'], ['note', 'NOTIZ']] as const) {
    if (values[key] !== initial[key]) result[field] = optionalText(values[key])
  }
  for (const [key, field] of [['notable', 'B'], ['marked', 'X'], ['private', 'PRIVAT']] as const) {
    if (values[key] !== initial[key]) result[field] = flagValue(values[key])
  }
  if (values.startCleared || values.start.day !== initial.start.day || values.start.month !== initial.start.month) result.SPERRDATAB = recurringDayNumber(values.start.day, values.start.month)
  if (values.endCleared || values.end.day !== initial.end.day || values.end.month !== initial.end.month) result.SPERRDATBIS = recurringDayNumber(values.end.day, values.end.month)
  return result
}

function RecurringBound({ title, name, value, onChange, onClear }: { title: string; name: string; value: { day: string; month: string }; onChange: (value: { day: string; month: string }) => void; onClear: () => void }) {
  const { t, locale } = useI18n()
  return <fieldset className={styles.grid}><legend>{title}</legend>
    <label className={styles.field}>{t('edit.day')}<input name={name} type="number" min={1} max={31} value={value.day} onChange={(e) => onChange({ ...value, day: e.target.value })} /></label>
    <label className={styles.field}>{t('edit.month')}<select value={value.month} onChange={(e) => onChange({ ...value, month: e.target.value })}>
      <option value="">{t('edit.none')}</option>
      {Array.from({ length: 12 }, (_, i) => <option key={i} value={i + 1}>{new Intl.DateTimeFormat(locale, { month: 'long', timeZone: 'UTC' }).format(new Date(Date.UTC(2001, i, 1)))}</option>)}
    </select></label>
    <Button type="button" className={styles.button} onPress={onClear}>{t('edit.clearDate')}</Button>
  </fieldset>
}

export function SummitEditor({
  detail,
  onCancel,
  onSaved,
  isMapView = false,
  onMapPickSessionChange,
}: {
  detail: GipfelDetail
  onCancel: () => void
  onSaved: (path: HierarchyPathSource, moved: boolean) => void
  isMapView?: boolean
  onMapPickSessionChange?: (session: MapPickSession | null) => void
}) {
  const { t } = useI18n()
  const qc = useQueryClient()
  const save = useSaveHierarchy()
  const groupSave = useSaveHierarchy()
  const [baseline] = useState(() => initialValues(detail))
  const [values, setValues] = useState(baseline)
  const [error, setError] = useState<unknown>(null)
  const [groupError, setGroupError] = useState<unknown>(null)
  const [newGroup, setNewGroup] = useState<string | null>(null)
  const [pickingOnMainMap, setPickingOnMainMap] = useState(false)
  const [pickerModalOpen, setPickerModalOpen] = useState(false)

  const areaId = Number(values.area)
  const areas = useQuery(queries.gebiete())
  const groups = useQuery({ ...queries.gruppen(areaId), enabled: Number.isInteger(areaId) && areaId > 0 })
  const types = useQuery(queries.gipfeltypen())
  const quality = useQuery(queries.editLookup('q'))
  const status = useQuery(queries.editLookup('status'))
  const pending = save.isPending || groupSave.isPending
  const guard = useEditorGuard(JSON.stringify(values) !== JSON.stringify(baseline) || Boolean(newGroup?.trim()), pending)
  const change = <K extends keyof Values>(key: K, value: Values[K]) => setValues((previous) => ({ ...previous, [key]: value }))
  const mismatched = values.area !== baseline.area && values.group !== '' && !(groups.data ?? []).some((group) => String(group.ID) === values.group && group.GEBIET_ID === areaId)

  const parsedCoords = parseCoordinates(values.coordinates)
  const coordsDirty = values.coordinates !== baseline.coordinates
  const draftLat = parsedCoords.status === 'valid' ? parsedCoords.lat : null
  const draftLon = parsedCoords.status === 'valid' ? parsedCoords.lon : null
  const draftCoords: DraftCoords | null =
    draftLat !== null && draftLon !== null ? { lat: draftLat, lon: draftLon } : null
  const coordValidationKey: MessageKey | null =
    coordsDirty && parsedCoords.status === 'invalid' ? COORD_ERROR_KEY[parsedCoords.error] : null

  // Coordinate live click-to-place picking on the main map when in view=map
  useEffect(() => {
    if (!isMapView || !onMapPickSessionChange) return
    if (!pickingOnMainMap) {
      onMapPickSessionChange(null)
      return
    }
    const coords: DraftCoords | null =
      draftLat !== null && draftLon !== null ? { lat: draftLat, lon: draftLon } : null
    onMapPickSessionChange({
      active: true,
      coords,
      onPicked: (picked) => {
        setValues((previous) => ({
          ...previous,
          coordinates: formatWgs84(picked.lat, picked.lon),
        }))
        setError(null)
      },
      onCancel: () => setPickingOnMainMap(false),
    })
  }, [isMapView, onMapPickSessionChange, pickingOnMainMap, draftLat, draftLon])

  useEffect(() => () => {
    onMapPickSessionChange?.(null)
  }, [onMapPickSessionChange])

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError(null)
    if (!values.name.trim()) { setError(new Error(t('edit.requiredName'))); return }
    if (mismatched) { rejectEditorField(event.currentTarget, 'group', t('edit.groupMismatch')); return }
    if (coordValidationKey) { setError(new Error(t(coordValidationKey))); return }
    for (const bound of ['start', 'end'] as const) {
      try { recurringDayNumber(values[bound].day, values[bound].month) }
      catch { rejectEditorField(event.currentTarget, bound, t('edit.invalidRecurringDate')); return }
    }
    try {
      const result = await save.mutateAsync({ entity: 'gipfel', id: detail.ID, payload: summitPayload(values, baseline) })
      qc.setQueryData(['gipfel', 'detail', result.ID], result)
      setPickingOnMainMap(false)
      onMapPickSessionChange?.(null)
      guard.acceptChanges()
      onSaved(detailPath('gipfel', result), values.area !== baseline.area || values.group !== baseline.group)
    } catch (failure) { setError(failure) }
  }
  const createGroup = async () => {
    if (newGroup == null || !newGroup.trim()) { setGroupError(new Error(t('edit.requiredName'))); return }
    setGroupError(null)
    try {
      const result = await groupSave.mutateAsync({ entity: 'gruppe', payload: { GRUPPE: newGroup.trim(), GEBIET_ID: areaId } })
      qc.setQueryData<GruppeLookup[]>(queries.gruppen(areaId).queryKey, (previous) => [...(previous ?? []).filter((group) => group.ID !== result.ID), { ID: result.ID, GRUPPE: newGroup.trim(), GEBIET_ID: areaId }])
      change('group', String(result.ID))
      setNewGroup(null)
    } catch (failure) { setGroupError(failure) }
  }
  const ratings = (quality.data ?? []).map((row) => ({ id: row.ID, label: 'Q' in row ? row.Q ?? String(row.ID) : String(row.ID) }))
  const selectedArea = (areas.data ?? []).find((row) => row.ID === areaId)

  const handlePickButtonPress = () => {
    if (isMapView && onMapPickSessionChange) {
      setPickingOnMainMap((prev) => !prev)
    } else {
      setPickerModalOpen(true)
    }
  }

  return <>
    <EditorForm onSubmit={(event) => { void submit(event) }}>
      <fieldset className={styles.form} disabled={pending}>
        <label className={styles.field}>{t('edit.name')}<input required value={values.name} onChange={(e) => change('name', e.target.value)} /></label>
        <EditorChoice label={t('gebiet.title')} required value={values.area} options={(areas.data ?? []).map((row) => ({ id: row.ID, label: row.GEBIET }))} onChange={(value) => change('area', value)} />
        <EditorChoice label={t('gruppe.title')} name="group" value={values.group} options={(groups.data ?? []).map((row) => ({ id: row.ID, label: row.GRUPPE }))} onChange={(value) => change('group', value)} />
        {mismatched ? <p>{t('edit.groupMismatch')}</p> : null}
        <div className={styles.actions}>
          <Button type="button" className={styles.button} onPress={() => change('group', '')}>{t('edit.clearGroup')}</Button>
          <Button type="button" className={styles.button} onPress={() => setNewGroup('')}>{t('edit.addEntity', { entity: t('gruppe.title') })}</Button>
        </div>
        {newGroup !== null ? <fieldset className={styles.form}>
          <legend>{t('edit.createTitle', { entity: t('gruppe.title') })}</legend>
          <label className={styles.field}>{t('edit.groupName')}<input value={newGroup} onChange={(e) => setNewGroup(e.target.value)} /></label>
          <p>{t('edit.inlineGroupHint')}</p>
          <Button type="button" className={styles.button} onPress={() => { void createGroup() }}>{t('edit.createGroup')}</Button>
          <Button type="button" className={styles.button} onPress={() => setNewGroup(null)}>{t('edit.cancel')}</Button>
        </fieldset> : null}
        <EditorError error={groupError} />
        <EditorChoice label={t('col.typ')} value={values.type} options={(types.data ?? []).map((row) => ({ id: row.ID, label: row.TYP ?? String(row.ID) }))} onChange={(value) => change('type', value)} />
        <EditorChoice label={t('col.quality')} value={values.quality} options={ratings} onChange={(value) => change('quality', value)} />
        <EditorChoice label={t('detail.childFriendly')} value={values.children} options={ratings} onChange={(value) => change('children', value)} />
        <label className={styles.field}>{t('edit.height')}<input type="number" value={values.height} onChange={(e) => change('height', e.target.value)} /></label>

        <div className={styles.field}>
          <label className={styles.field}>
            {t('coords.label')}
            <input
              type="text"
              placeholder={t('coords.placeholder')}
              value={values.coordinates}
              onChange={(e) => {
                setError(null)
                change('coordinates', e.target.value)
              }}
            />
          </label>
          {parsedCoords.status === 'valid' ? (
            <output className="text-dim">
              {t('coords.preview', {
                format: parsedCoords.format,
                coords: formatWgs84(parsedCoords.lat, parsedCoords.lon),
              })}
            </output>
          ) : null}
          {coordValidationKey ? (
            <p className={styles.error} role="alert">{t(coordValidationKey)}</p>
          ) : null}
          <div className={styles.actions}>
            <Button
              type="button"
              className={styles.button}
              onPress={handlePickButtonPress}
            >
              {pickingOnMainMap ? t('map.pickCancel') : t('map.pickAction')}
            </Button>
            <Button
              type="button"
              className={styles.button}
              isDisabled={values.coordinates.trim() === ''}
              onPress={() => {
                setError(null)
                change('coordinates', '')
              }}
            >
              {t('coords.clear')}
            </Button>
          </div>
        </div>

        <EditorSection title={t('edit.summitDetails')}>
        <label className={styles.field}>{t('detail.altName')}<input value={values.alt} onChange={(e) => change('alt', e.target.value)} /></label>
        <label><input type="checkbox" checked={values.notable} onChange={(e) => change('notable', e.target.checked)} /> {t('weg.flagNotable')}</label>
        <label><input type="checkbox" checked={values.marked} onChange={(e) => change('marked', e.target.checked)} /> {t('weg.flagMarked')}</label>
        <label><input type="checkbox" checked={values.private} onChange={(e) => change('private', e.target.checked)} /> {t('weg.flagPrivate')}</label>
        </EditorSection>
        <EditorSection title={t('detail.closure')}>
        <EditorChoice label={t('detail.closure')} value={values.status} options={(status.data ?? []).map((row) => ({ id: row.ID, label: 'STATUS' in row ? row.STATUS ?? String(row.ID) : String(row.ID) }))} onChange={(value) => change('status', value)} />
        <RecurringBound title={t('detail.from')} name="start" value={values.start} onChange={(value) => { change('start', value); change('startCleared', false) }} onClear={() => { change('start', { day: '', month: '' }); change('startCleared', true) }} />
        <RecurringBound title={t('detail.until')} name="end" value={values.end} onChange={(value) => { change('end', value); change('endCleared', false) }} onClear={() => { change('end', { day: '', month: '' }); change('endCleared', true) }} />
        </EditorSection>
        <label className={styles.field}>{t('detail.note')}<textarea value={values.note} onChange={(e) => change('note', e.target.value)} /></label>
      </fieldset>
      <EditorError error={error} />
      <EditorActions isPending={pending} onCancel={onCancel} />
    </EditorForm>

    {pickerModalOpen ? (
      <Suspense fallback={null}>
        <MapCoordinatePickerModal
          isOpen={pickerModalOpen}
          initialCoords={draftCoords}
          gebietId={Number.isInteger(areaId) && areaId > 0 ? areaId : detail.GEBIET_ID}
          regionId={selectedArea?.REGION_ID ?? detail.REGION_ID}
          onCancel={() => setPickerModalOpen(false)}
          onConfirm={(picked) => {
            setError(null)
            change('coordinates', formatWgs84(picked.lat, picked.lon))
            setPickerModalOpen(false)
          }}
        />
      </Suspense>
    ) : null}
  </>
}
