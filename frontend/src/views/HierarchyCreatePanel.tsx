import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { queries, useSaveHierarchy } from '../api/queries.ts'
import type { HierarchyEntity, HierarchySaveRequest, WegeFilterParams, WegeTreeParams } from '../api/types.ts'
import { DetailPanel } from '../components/DetailPanel.tsx'
import { EditorActions, EditorError } from '../components/EditControls.tsx'
import { useEditorGuard } from '../components/EditorGuard.tsx'
import styles from '../components/EditControls.module.css'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'

export type CreationContext = { entity: 'land' } | {
  entity: Exclude<HierarchyEntity, 'land'>
  parentId: number
  parentName: string
  gruppeId?: number
}

const titleKeys = { land: 'land.title', region: 'region.title', gebiet: 'gebiet.title', gruppe: 'gruppe.title', gipfel: 'gipfel.title', weg: 'weg.title' } as const
export const entityLabel = (t: I18n['t'], entity: HierarchyEntity) => t(titleKeys[entity])

function creationPayload(context: CreationContext, name: string, code: string): HierarchySaveRequest {
  switch (context.entity) {
    case 'land': return { entity: 'land', payload: { LAND: name, NKZ: code } }
    case 'region': return { entity: 'region', payload: { REGION: name, LAND_ID: context.parentId } }
    case 'gebiet': return { entity: 'gebiet', payload: { GEBIET: name, REGION_ID: context.parentId } }
    case 'gruppe': return { entity: 'gruppe', payload: { GRUPPE: name, GEBIET_ID: context.parentId } }
    case 'gipfel': return { entity: 'gipfel', payload: { GIPFEL: name, GEBIET_ID: context.parentId, GRUPPE_ID: context.gruppeId ?? null } }
    case 'weg': return { entity: 'weg', payload: { WEG: name, GIPFEL_ID: context.parentId } }
  }
}

function visibilityScope(context: CreationContext): Pick<WegeTreeParams, 'level' | 'parent_id'> {
  switch (context.entity) {
    case 'land': return { level: 'land' }
    case 'region': return { level: 'region', parent_id: context.parentId }
    case 'gebiet': return { level: 'gebiet', parent_id: context.parentId }
    case 'gruppe': return { level: 'gebiet_children', parent_id: context.parentId }
    case 'gipfel': return context.gruppeId === undefined ? { level: 'gebiet_children', parent_id: context.parentId } : { level: 'gruppe_gipfel', parent_id: context.gruppeId }
    case 'weg': return { level: 'wege', parent_id: context.parentId }
  }
}

const resourceKeys = { land: 'laender', region: 'regionen', gebiet: 'gebiete', gruppe: 'gipfelgruppen', gipfel: 'gipfel', weg: 'wege' } as const

export function HierarchyCreatePanel({ context, filters, onCancel, onCreated }: {
  context: CreationContext
  filters: WegeFilterParams
  onCancel: () => void
  onCreated: (id: number, excluded: boolean) => void
}) {
  const { t } = useI18n()
  const qc = useQueryClient()
  const save = useSaveHierarchy()
  const [name, setName] = useState('')
  const [code, setCode] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const guard = useEditorGuard(name !== '' || code !== '', pending)
  const nameInput = useRef<HTMLInputElement>(null)
  useEffect(() => { nameInput.current?.focus() }, [])
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (pending) return
    if (!name.trim()) { setError(new Error(t('edit.requiredName'))); return }
    setPending(true)
    setError(null)
    let record
    try { record = await save.mutateAsync(creationPayload(context, name.trim(), code.trim())) }
    catch (failure) { setError(failure); setPending(false); return }
    qc.setQueryData([resourceKeys[context.entity], 'detail', record.ID], record)
    let excluded = false
    try {
      const branch = await qc.fetchQuery(queries.wegeTree({ ...filters, ...visibilityScope(context) }))
      const items = branch.level === 'gebiet_children' ? context.entity === 'gruppe' ? branch.gruppen : branch.gipfel : branch.items
      excluded = !items.some((item) => item.ID === record.ID)
    } catch {
      // The write succeeded. A failed view refresh must not invite a duplicate POST.
    }
    setPending(false)
    guard.acceptChanges()
    onCreated(record.ID, excluded)
  }
  return <DetailPanel isOpen mode="responsive" title={t('edit.createTitle', { entity: entityLabel(t, context.entity) })} onClose={onCancel}>
    <form className={styles.form} onSubmit={(event) => { void submit(event) }}>
      <fieldset disabled={pending} className={styles.form}>
        <label className={styles.field}>{t('edit.name')}<input ref={nameInput} required value={name} onChange={(event) => setName(event.target.value)} /></label>
        {context.entity === 'land' ? <label className={styles.field}>{t('detail.countryCode')}<input required value={code} onChange={(event) => setCode(event.target.value)} /></label>
          : <label className={styles.field}>{t('edit.parent', { name: context.parentName })}<input readOnly value={context.parentId} /></label>}
        {context.entity === 'gipfel' && context.gruppeId !== undefined ? <label className={styles.field}>{t('gruppe.title')}<input readOnly value={context.gruppeId} /></label> : null}
      </fieldset>
      <EditorError error={error} />
      <EditorActions isPending={pending} onCancel={onCancel} />
    </form>
  </DetailPanel>
}
