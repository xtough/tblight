import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState, type FormEvent } from 'react'
import { Button } from 'react-aria-components'
import { flushSync } from 'react-dom'
import { queries, useCreateBegehung, useUpdateBegehung } from '../api/queries.ts'
import type { BegehungDetail } from '../api/types.ts'
import { EditorActions, EditorChoice, EditorError } from '../components/EditControls.tsx'
import { useEditorGuard } from '../components/EditorGuard.tsx'
import { EditorForm, EditorSection, rejectEditorField } from '../components/EditorForm.tsx'
import { useAscentSession } from '../components/AscentSession.tsx'
import { OrderedDraftList } from '../components/OrderedDraftList.tsx'
import styles from '../components/EditControls.module.css'
import { ascentPayload, initialTeam, isExactDate, localDate, newPartner, suggestedGrade, type DraftPartner } from '../domain/ascent-edit.ts'
import { personName } from '../domain/format.ts'
import { textInput } from '../domain/edit.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

export function AscentEditor({ initial, routeId, date, ownerId, onCancel, onSaved }: {
  initial?: BegehungDetail; routeId?: number; date?: string; ownerId?: number | null; onCancel: () => void; onSaved: (record: BegehungDetail) => void
}) {
  const { t } = useI18n()
  const session = useAscentSession()
  const qc = useQueryClient()
  const create = useCreateBegehung()
  const update = useUpdateBegehung()
  const [baseline] = useState(() => ({ route: textInput(initial?.WEG_ID ?? routeId), date: initial ? initial.DATUM ?? '' : date ?? localDate(), note: initial?.NOTIZ ?? '', gez: textInput(initial?.GEZ), team: initialTeam(initial, ownerId) }))
  const [values, setValues] = useState(baseline)
  const nextKey = useRef(0)
  const [page, setPage] = useState(1)
  const [searchDraft, setSearchDraft] = useState('')
  const [search, setSearch] = useState('')
  const [error, setError] = useState<unknown>(null)
  const pending = create.isPending || update.isPending
  const guard = useEditorGuard(JSON.stringify(values) !== JSON.stringify(baseline), pending)
  const routes = useQuery(queries.wege({ page, page_size: 50, search: search || undefined }))
  const selectedRoute = useQuery({ ...queries.wegDetail(Number(values.route)), enabled: Number(values.route) > 0 })
  const people = useQuery(queries.personen())
  const roles = useQuery(queries.begart())
  const stylesQuery = useQuery(queries.begstil())
  const grades = useQuery(queries.grades())
  const readOnlyDate = initial?.DU === 'T'
  const invalidHistoricalDate = initial !== undefined && !isExactDate(initial.DATUM)
  const changePartner = <K extends keyof DraftPartner>(key: string, field: K, value: DraftPartner[K]) => setValues((old) => ({ ...old, team: old.team.map((row) => row.key === key ? { ...row, [field]: value } : row) }))
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError(null)
    if (!isExactDate(values.date) || invalidHistoricalDate) { rejectEditorField(event.currentTarget, 'date', t('begehungen.invalidDate')); return }
    try {
      const payload = ascentPayload(values.route, values.date, values.note, values.gez, values.team, baseline, initial !== undefined)
      const result = initial ? await update.mutateAsync({ id: initial.ID, payload }) : await create.mutateAsync(payload)
      qc.setQueryData(['begehungen', 'detail', result.ID], result)
      session.remember(result)
      guard.acceptChanges()
      onSaved(result)
    } catch (failure) { setError(failure) }
  }
  const routeOptions = (routes.data?.items ?? []).map((row) => ({ id: row.ID, label: [row.WEG, row.GIPFEL].filter(Boolean).join(' · ') || `#${row.ID}` }))
  if (values.route !== '' && !routeOptions.some((row) => String(row.id) === values.route)) routeOptions.push({ id: Number(values.route), label: selectedRoute.data?.WEG ?? (Number(values.route) === initial?.WEG_ID ? initial.WEG : null) ?? `#${values.route}` })
  if (invalidHistoricalDate) return <p>{t('edit.historicalReadOnly')}</p>
  return <EditorForm onSubmit={(event) => { void submit(event) }}>
    <fieldset className={styles.form} disabled={pending}>
      <label className={styles.field}>{t('edit.routeSearch')}<input value={searchDraft} onChange={(e) => setSearchDraft(e.target.value)} /></label>
      <Button type="button" className={styles.button} onPress={() => { setSearch(searchDraft.trim()); setPage(1) }}>{t('edit.findRoute')}</Button>
      <EditorChoice label={t('weg.title')} required value={values.route} options={routeOptions} onChange={(route) => setValues((old) => ({ ...old, route }))} />
      {routes.data && routes.data.total > 50 ? <div className={styles.actions}>
        <Button type="button" className={styles.button} isDisabled={page <= 1} onPress={() => setPage(page - 1)}>{t('pager.prev')}</Button>
        <output>{t('edit.choicePage', { page, count: Math.ceil(routes.data.total / 50) })}</output>
        <Button type="button" className={styles.button} isDisabled={page * 50 >= routes.data.total} onPress={() => setPage(page + 1)}>{t('pager.next')}</Button>
      </div> : null}
      <label className={styles.field}>{t('col.datum')}<input name="date" type="date" required readOnly={readOnlyDate} value={values.date} onChange={(e) => setValues((old) => ({ ...old, date: e.target.value }))} /></label>
      <div className={styles.actions}>
        <Button type="button" className={styles.button} isDisabled={readOnlyDate} onPress={() => setValues((old) => ({ ...old, date: localDate() }))}>{t('edit.today')}</Button>
        <Button type="button" className={styles.button} isDisabled={readOnlyDate || session.last === null} onPress={() => { if (session.last) setValues((old) => ({ ...old, date: session.last!.date })) }}>{t('edit.lastDate')}</Button>
        <Button type="button" className={styles.button} isDisabled={session.last === null} onPress={() => { if (session.last) setValues((old) => ({ ...old, team: session.last!.team.map((row) => ({ ...row })) })) }}>{t('edit.repeatTeam')}</Button>
      </div>
      {readOnlyDate ? <p>{initial.DU_TEXT || t('edit.uncertainReadOnly')}</p> : null}
      <EditorSection title={t('edit.ascentDetails')}>
      <label className={styles.field}>{t('begehung.routeNumber')}<input type="number" min={0} max={99} value={values.gez} onChange={(e) => setValues((old) => ({ ...old, gez: e.target.value }))} /></label>
      <label className={styles.field}>{t('detail.note')}<textarea value={values.note} onChange={(e) => setValues((old) => ({ ...old, note: e.target.value }))} /></label>
      </EditorSection>
      <OrderedDraftList items={values.team} itemKey={(row) => row.key} textValue={(row) => personName((people.data ?? []).find((person) => String(person.ID) === row.person)?.VORNAME ?? '', (people.data ?? []).find((person) => String(person.ID) === row.person)?.NAME ?? '') || `#${row.person || row.key}`} label={t('begehung.team')} disabled={pending} onChange={(team) => setValues((old) => ({ ...old, team }))}>{(row) => {
        const evaluation = (stylesQuery.data ?? []).find((style) => String(style.ID) === row.style)?.BEWERTUNG
        const suggested = suggestedGrade(selectedRoute.data, evaluation)
        const gradeLabel = (grades.data ?? []).find((grade) => grade.GRDX === suggested)?.GRDR ?? (suggested == null ? t('edit.none') : String(suggested))
        return <fieldset key={row.key} className={styles.form}><legend>{t('edit.ropeMember')}</legend>
          <EditorChoice label={t('col.person')} name={`person-${row.key}`} required value={row.person} options={(people.data ?? []).map((person) => ({ id: person.ID, label: personName(person.VORNAME, person.NAME) }))} onChange={(value) => changePartner(row.key, 'person', value)} />
          <EditorChoice label={t('col.art')} required value={row.role} options={(roles.data ?? []).map((role) => ({ id: role.ID, label: role.ART ?? `#${role.ID}` }))} onChange={(value) => changePartner(row.key, 'role', value)} />
          <EditorChoice label={t('col.stil')} value={row.style} options={(stylesQuery.data ?? []).map((style) => ({ id: style.ID, label: style.STIL ?? `#${style.ID}` }))} onChange={(value) => changePartner(row.key, 'style', value)} />
          <label><input type="checkbox" checked={row.attempt} onChange={(e) => changePartner(row.key, 'attempt', e.target.checked)} /> {t('edit.attempt')}</label>
          <EditorSection title={t('edit.partnerDetails')}>
          <label className={styles.field}>{t('edit.partnerNote')}<textarea value={row.note} onChange={(e) => changePartner(row.key, 'note', e.target.value)} /></label>
          <label><input type="checkbox" checked={row.override} onChange={(e) => changePartner(row.key, 'override', e.target.checked)} /> {t('edit.gradeOverride')}</label>
          {row.override ? <EditorChoice label={t('col.grad')} value={row.grade} options={(grades.data ?? []).map((grade) => ({ id: grade.GRDX, label: grade.GRDR ?? `#${grade.GRDX}` }))} onChange={(value) => changePartner(row.key, 'grade', value)} /> : <p>{t('edit.autoGrade', { grade: gradeLabel })}</p>}
          </EditorSection>
          <Button type="button" className={styles.button} onPress={(event) => {
            const form = event.target.closest('form')
            const index = values.team.indexOf(row)
            const next = values.team[index + 1] ?? values.team[index - 1]
            flushSync(() => setValues((old) => ({ ...old, team: old.team.filter((entry) => entry.key !== row.key) })))
            const target = next ? form?.elements.namedItem(`person-${next.key}`) : form?.elements.namedItem('addPartner')
            if (target instanceof HTMLElement) target.focus()
          }}>{t('edit.removePartner')}</Button>
        </fieldset>
      }}</OrderedDraftList>
      <Button type="button" name="addPartner" className={styles.button} onPress={(event) => {
        const form = event.target.closest('form')
        const key = `new-${nextKey.current}`
        nextKey.current += 1
        flushSync(() => setValues((old) => ({ ...old, team: [...old.team, newPartner(key)] })))
        const target = form?.elements.namedItem(`person-${key}`)
        if (target instanceof HTMLElement) target.focus()
      }}>{t('edit.addPartner')}</Button>
    </fieldset>
    <EditorError error={error} />
    <EditorActions isPending={pending} onCancel={onCancel} />
  </EditorForm>
}
