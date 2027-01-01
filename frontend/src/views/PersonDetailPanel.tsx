import { Link } from '@tanstack/react-router'
import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { ApiError } from '../api/client.ts'
import { useCreateNutzer, useCreatePerson, useDeletePerson, usePersonDetail, useUpdatePerson } from '../api/queries.ts'
import type { PersonBegehung, PersonDetail, PersonInput } from '../api/types.ts'
import { Grade, Tag } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection, KeyValue, type DetailPanelMode } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatCount, orDash, personName } from '../domain/format.ts'
import { formatNodeKey } from '../domain/search.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import styles from './PersonDetailPanel.module.css'
import compact from '../components/EditControls.module.css'
import { EditorForm, rejectEditorField } from '../components/EditorForm.tsx'
import { useEditorGuard } from '../components/EditorGuard.tsx'

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/
const INITIAL_ASCENT_LIMIT = 200

function errorReason(error: unknown, t: I18n['t']): string {
  if (error instanceof ApiError) {
    if (typeof error.detail === 'string' && error.detail.trim() !== '') return error.detail
    if (error.detail && typeof error.detail === 'object' && 'message' in error.detail) {
      return String((error.detail as { message: unknown }).message)
    }
    return t('state.serverError', { status: error.status })
  }
  if (error instanceof Error) return error.message
  return t('state.unknownError')
}

function extractDependentCount(error: unknown, table: string): number | null {
  if (!(error instanceof ApiError) || error.status !== 409) return null
  if (!error.detail || typeof error.detail !== 'object' || !('dependents' in error.detail)) return null
  const deps = (error.detail as { dependents?: Record<string, unknown> }).dependents
  const count = deps?.[table]
  return typeof count === 'number' && count > 0 ? count : null
}

interface PersonFormValues {
  VORNAME: string
  NAME: string
  SPITZNAME: string
  GEB: string
  GEST: string
  PRIOR: string
  NOTIZ: string
}

function toPayload(values: PersonFormValues): PersonInput {
  const priorRaw = values.PRIOR.trim()
  const priorNum = priorRaw === '' ? null : Number(priorRaw)
  return {
    VORNAME: values.VORNAME.trim() || null,
    NAME: values.NAME.trim() || null,
    SPITZNAME: values.SPITZNAME.trim() || null,
    GEB: values.GEB.trim() || null,
    GEST: values.GEST.trim() || null,
    NOTIZ: values.NOTIZ.trim() || null,
    PRIOR: priorNum !== null && Number.isInteger(priorNum) ? priorNum : null,
  }
}

export function PersonForm({
  initial,
  isPending,
  error,
  extraFields,
  onSubmit,
  onCancel,
}: {
  initial: PersonFormValues
  isPending: boolean
  error: string | null
  extraFields?: ReactNode
  onSubmit: (payload: PersonInput, acceptChanges: () => void) => void
  onCancel: () => void
}) {
  const { t } = useI18n()
  const firstId = useId()
  const lastId = useId()
  const nickId = useId()
  const priorId = useId()
  const gebId = useId()
  const gestId = useId()
  const noteId = useId()

  const [values, setValues] = useState<PersonFormValues>(initial)
  const guard = useEditorGuard(JSON.stringify(values) !== JSON.stringify(initial), isPending)

  const setField = (key: keyof PersonFormValues) => (val: string) => {
    setValues((prev) => ({ ...prev, [key]: val }))
  }

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (!values.VORNAME.trim() && !values.NAME.trim()) {
      rejectEditorField(e.currentTarget, 'firstName', t('personen.nameValidation'))
      return
    }
    const geb = values.GEB.trim()
    const gest = values.GEST.trim()
    if ((geb && !ISO_DATE_RE.test(geb)) || (gest && !ISO_DATE_RE.test(gest))) {
      rejectEditorField(e.currentTarget, geb && !ISO_DATE_RE.test(geb) ? 'born' : 'died', t('personen.dateValidation'))
      return
    }
    onSubmit(toPayload(values), guard.acceptChanges)
  }

  return (
    <EditorForm className={`${styles.form} ${compact.form}`} onSubmit={handleSubmit}>
      <div className={styles.row}>
        <label className={styles.field} htmlFor={firstId}>
          <span>{t('personen.fieldFirstName')}</span>
          <input
            id={firstId}
            name="firstName"
            type="text"
            className={styles.input}
            value={values.VORNAME}
            onChange={(e) => setField('VORNAME')(e.target.value)}
          />
        </label>
        <label className={styles.field} htmlFor={lastId}>
          <span>{t('personen.fieldLastName')}</span>
          <input
            id={lastId}
            type="text"
            className={styles.input}
            value={values.NAME}
            onChange={(e) => setField('NAME')(e.target.value)}
          />
        </label>
      </div>

      <div className={styles.row}>
        <label className={styles.field} htmlFor={nickId}>
          <span>{t('personen.fieldNickname')}</span>
          <input
            id={nickId}
            type="text"
            className={styles.input}
            value={values.SPITZNAME}
            onChange={(e) => setField('SPITZNAME')(e.target.value)}
          />
        </label>
        <label className={styles.field} htmlFor={priorId}>
          <span>{t('personen.fieldPriority')}</span>
          <input
            id={priorId}
            type="number"
            step="1"
            className={styles.input}
            value={values.PRIOR}
            onChange={(e) => setField('PRIOR')(e.target.value)}
          />
        </label>
      </div>

      <div className={styles.row}>
        <label className={styles.field} htmlFor={gebId}>
          <span>{t('personen.fieldBorn')}</span>
          <input
            id={gebId}
            name="born"
            type="text"
            className={styles.input}
            placeholder={t('personen.datePlaceholder')}
            value={values.GEB}
            onChange={(e) => setField('GEB')(e.target.value)}
          />
        </label>
        <label className={styles.field} htmlFor={gestId}>
          <span>{t('personen.fieldDied')}</span>
          <input
            id={gestId}
            name="died"
            type="text"
            className={styles.input}
            placeholder={t('personen.datePlaceholder')}
            value={values.GEST}
            onChange={(e) => setField('GEST')(e.target.value)}
          />
        </label>
      </div>

      <label className={styles.field} htmlFor={noteId}>
        <span>{t('personen.fieldNote')}</span>
        <textarea
          id={noteId}
          className={styles.textarea}
          value={values.NOTIZ}
          onChange={(e) => setField('NOTIZ')(e.target.value)}
        />
      </label>

      {extraFields}

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.actions}>
        <button type="submit" className={`${styles.btn} ${styles.btnPrimary}`} disabled={isPending}>
          {isPending ? t('personen.saving') : t('personen.save')}
        </button>
        <button type="button" className={styles.btn} onClick={() => guard.requestDiscard(onCancel)} disabled={isPending}>
          {t('personen.cancel')}
        </button>
      </div>
    </EditorForm>
  )
}

export function PersonCreatePanel({
  mode = 'responsive',
  canSetOwner = false,
  defaultSetOwner = false,
  onClose,
  onCreated,
}: {
  mode?: DetailPanelMode
  canSetOwner?: boolean
  defaultSetOwner?: boolean
  onClose: () => void
  onCreated: (created: PersonDetail, promoteError?: string) => void
}) {
  const { t } = useI18n()
  const ownerCheckId = useId()
  const createMutation = useCreatePerson()
  const createNutzerMutation = useCreateNutzer()
  const [setAsOwner, setSetAsOwner] = useState(canSetOwner && defaultSetOwner)
  const [error, setError] = useState<string | null>(null)

  const isPending = createMutation.isPending || createNutzerMutation.isPending

  const handleSubmit = async (payload: PersonInput, acceptChanges: () => void) => {
    setError(null)
    try {
      const created = await createMutation.mutateAsync(payload)
      if (canSetOwner && setAsOwner) {
        try {
          await createNutzerMutation.mutateAsync({ PERSON: created.ID })
        } catch (err) {
          acceptChanges()
          onCreated(created, t('personen.setOwnerFailed', { reason: errorReason(err, t) }))
          return
        }
      }
      acceptChanges()
      onCreated(created)
    } catch (err) {
      setError(t('personen.saveFailed', { reason: errorReason(err, t) }))
    }
  }

  return (
    <DetailPanel isOpen editing mode={mode} onClose={onClose} title={t('personen.newTitle')}>
      <PersonForm
        initial={{ VORNAME: '', NAME: '', SPITZNAME: '', GEB: '', GEST: '', PRIOR: '', NOTIZ: '' }}
        isPending={isPending}
        error={error}
        extraFields={
          canSetOwner ? (
            <label className={styles.checkboxField} htmlFor={ownerCheckId}>
              <input
                id={ownerCheckId}
                type="checkbox"
                className={styles.checkboxInput}
                checked={setAsOwner}
                disabled={isPending}
                onChange={(e) => setSetAsOwner(e.target.checked)}
              />
              <span>{t('personen.setOwnerCheckbox')}</span>
            </label>
          ) : null
        }
        onSubmit={(payload, acceptChanges) => void handleSubmit(payload, acceptChanges)}
        onCancel={onClose}
      />
    </DetailPanel>
  )
}

type DeleteStage =
  | { kind: 'idle' }
  | { kind: 'confirm_plain' }
  | { kind: 'confirm_force'; seilschaftCount: number }

export function PersonDetailPanel({
  id,
  mode = 'responsive',
  canPromoteOwner = false,
  initialError = null,
  onClose,
  onOpenBegehung,
  onDeleted,
}: {
  id: number
  mode?: DetailPanelMode
  canPromoteOwner?: boolean
  initialError?: string | null
  onClose: () => void
  onOpenBegehung: (begId: number) => void
  onDeleted: () => void
}) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const query = usePersonDetail(id)
  const updateMutation = useUpdatePerson()
  const deleteMutation = useDeletePerson()
  const createNutzerMutation = useCreateNutzer()

  const [editing, setEditing] = useState(false)
  const [deleteStage, setDeleteStage] = useState<DeleteStage>({ kind: 'idle' })
  const [actionError, setActionError] = useState<string | null>(initialError)
  const [showAllAscents, setShowAllAscents] = useState(false)

  const d = query.data
  const displayName = d?.ID ? personName(d.VORNAME, d.NAME) : undefined
  const title = displayName ?? (query.isPending ? t('state.loading') : t('personen.title'))
  const subtitle = d?.ID && d.SPITZNAME ? d.SPITZNAME : undefined

  const handleUpdate = (payload: PersonInput, acceptChanges: () => void) => {
    setActionError(null)
    updateMutation.mutate(
      { id, payload },
      {
        onSuccess: () => { acceptChanges(); setEditing(false) },
        onError: (err) => setActionError(t('personen.saveFailed', { reason: errorReason(err, t) })),
      },
    )
  }

  const runDelete = (force: boolean) => {
    setActionError(null)
    deleteMutation.mutate(
      { id, force },
      {
        onSuccess: () => {
          setDeleteStage({ kind: 'idle' })
          onDeleted()
        },
        onError: (err) => {
          const seilCount = extractDependentCount(err, 'SEILSCHAFT')
          if (!force && seilCount !== null) {
            setDeleteStage({ kind: 'confirm_force', seilschaftCount: seilCount })
            return
          }
          setActionError(t('personen.deleteFailed', { reason: errorReason(err, t) }))
        },
      },
    )
  }

  const triggerDelete = (person: PersonDetail) => {
    setActionError(null)
    if (person.begehungen.length > 0) {
      // Safely probe non-forced delete so the backend returns authoritative SEILSCHAFT counts
      runDelete(false)
    } else {
      setDeleteStage({ kind: 'confirm_plain' })
    }
  }

  const handlePromoteOwner = (personId: number) => {
    setActionError(null)
    setDeleteStage({ kind: 'idle' })
    createNutzerMutation.mutate(
      { PERSON: personId },
      {
        onError: (err) => setActionError(t('personen.setOwnerFailed', { reason: errorReason(err, t) })),
      },
    )
  }

  return (
    <DetailPanel isOpen editing={editing} mode={mode} onClose={onClose} title={title} subtitle={subtitle}>
      <QueryView query={query}>
        {(person) =>
          !person.ID ? (
            <Empty>{t('personen.notFound')}</Empty>
          ) : editing ? (
            <PersonForm
              key={person.ID}
              initial={{
                VORNAME: person.VORNAME ?? '',
                NAME: person.NAME ?? '',
                SPITZNAME: person.SPITZNAME ?? '',
                GEB: person.GEB ?? '',
                GEST: person.GEST ?? '',
                PRIOR: person.PRIOR !== null && person.PRIOR !== undefined ? String(person.PRIOR) : '',
                NOTIZ: person.NOTIZ ?? '',
              }}
              isPending={updateMutation.isPending}
              error={actionError}
              onSubmit={handleUpdate}
              onCancel={() => {
                setEditing(false)
                setActionError(null)
              }}
            />
          ) : (
            <>
              <div className={styles.toolbar}>
                {canPromoteOwner && !person.IS_NUTZER ? (
                  <button
                    type="button"
                    className={`${styles.btn} ${styles.btnPrimary}`}
                    disabled={createNutzerMutation.isPending || deleteMutation.isPending}
                    onClick={() => handlePromoteOwner(person.ID)}
                  >
                    {createNutzerMutation.isPending ? t('personen.settingOwner') : t('personen.setOwner')}
                  </button>
                ) : null}
                <button
                  type="button"
                  className={styles.btn}
                  onClick={() => {
                    setActionError(null)
                    setDeleteStage({ kind: 'idle' })
                    setEditing(true)
                  }}
                >
                  {t('personen.edit')}
                </button>
                <button
                  type="button"
                  className={`${styles.btn} ${styles.btnDanger}`}
                  disabled={person.IS_NUTZER || deleteMutation.isPending}
                  onClick={() => triggerDelete(person)}
                >
                  {deleteMutation.isPending ? t('personen.deleting') : t('personen.delete')}
                </button>
                {person.IS_NUTZER ? (
                  <span className={styles.userNotice}>{t('personen.cannotDeleteUser')}</span>
                ) : null}
              </div>

              {deleteStage.kind === 'confirm_plain' ? (
                <div className={styles.confirmBox} role="alert">
                  <p className={styles.confirmText}>{t('personen.confirmDelete')}</p>
                  <div className={styles.actions}>
                    <button
                      type="button"
                      className={`${styles.btn} ${styles.btnDanger}`}
                      disabled={deleteMutation.isPending}
                      onClick={() => runDelete(false)}
                    >
                      {t('personen.delete')}
                    </button>
                    <button
                      type="button"
                      className={styles.btn}
                      disabled={deleteMutation.isPending}
                      onClick={() => setDeleteStage({ kind: 'idle' })}
                    >
                      {t('personen.cancel')}
                    </button>
                  </div>
                </div>
              ) : null}

              {deleteStage.kind === 'confirm_force' ? (
                <div className={styles.confirmBox} role="alert">
                  <p className={styles.confirmText}>
                    {t('personen.confirmDeleteSeilschaft', { count: fmt(deleteStage.seilschaftCount) })}
                  </p>
                  <div className={styles.actions}>
                    <button
                      type="button"
                      className={`${styles.btn} ${styles.btnPrimary}`}
                      disabled={deleteMutation.isPending}
                      onClick={() => runDelete(true)}
                    >
                      {t('personen.confirmDeleteForce')}
                    </button>
                    <button
                      type="button"
                      className={styles.btn}
                      disabled={deleteMutation.isPending}
                      onClick={() => setDeleteStage({ kind: 'idle' })}
                    >
                      {t('personen.cancel')}
                    </button>
                  </div>
                </div>
              ) : null}

              {actionError ? (
                <p className={styles.error} role="alert">
                  {actionError}
                </p>
              ) : null}

              {person.IS_OWNER || person.IS_NUTZER || person.IS_SEILPARTNER ? (
                <div className={styles.badges}>
                  {person.IS_OWNER ? <span className={styles.badgeAccent}>{t('personen.badgeOwner')}</span> : null}
                  {person.IS_NUTZER ? <Tag>{t('personen.badgeUser')}</Tag> : null}
                  {person.IS_SEILPARTNER ? <Tag>{t('personen.badgePartner')}</Tag> : null}
                </div>
              ) : null}

              {(() => {
                const metaItems: [string, ReactNode][] = []
                if (person.VORNAME) metaItems.push([t('personen.fieldFirstName'), person.VORNAME])
                if (person.NAME) metaItems.push([t('personen.fieldLastName'), person.NAME])
                if (person.SPITZNAME) metaItems.push([t('personen.fieldNickname'), person.SPITZNAME])
                if (person.GEB) metaItems.push([t('personen.fieldBorn'), person.GEB])
                if (person.GEST) metaItems.push([t('personen.fieldDied'), person.GEST])
                if (person.PRIOR !== null && person.PRIOR !== undefined) {
                  metaItems.push([t('personen.fieldPriority'), fmt(person.PRIOR)])
                }
                return metaItems.length > 0 ? (
                  <DetailSection title={t('detail.overview')}>
                    <KeyValue items={metaItems} />
                  </DetailSection>
                ) : null
              })()}

              {person.NOTIZ ? (
                <DetailSection title={t('detail.note')}>
                  <p className={styles.noteText}>{person.NOTIZ}</p>
                </DetailSection>
              ) : null}

              {person.summary.N_BEGEHUNGEN > 0 || person.summary.N_ATTEMPTS > 0 ? (
                <DetailSection
                  title={person.IS_OWNER ? t('personen.summaryOwnHeading') : t('personen.summaryHeading')}
                >
                  <KeyValue
                    items={[
                      [t('stats.ascents'), fmt(person.summary.N_BEGEHUNGEN)],
                      ...(person.summary.N_LEAD > 0 || person.summary.N_FOLLOW > 0
                        ? ([
                            [t('stats.lead'), fmt(person.summary.N_LEAD)],
                            [t('stats.follow'), fmt(person.summary.N_FOLLOW)],
                          ] as [string, ReactNode][])
                        : []),
                      ...(person.summary.N_ATTEMPTS > 0
                        ? ([[t('stats.attempts'), fmt(person.summary.N_ATTEMPTS)]] as [string, ReactNode][])
                        : []),
                      ...(person.summary.ERSTE
                        ? ([
                            [
                              t('personen.activeYears'),
                              person.summary.ERSTE === person.summary.LETZTE
                                ? person.summary.ERSTE
                                : `${person.summary.ERSTE} – ${person.summary.LETZTE ?? ''}`,
                            ],
                          ] as [string, ReactNode][])
                        : []),
                      ...(person.summary.MAX_GRAD_TEXT
                        ? ([
                            [
                              t('personen.maxGrade'),
                              <Grade
                                key="max-grade"
                                grdx={person.summary.MAX_GRDX}
                                text={person.summary.MAX_GRAD_TEXT}
                              />,
                            ],
                          ] as [string, ReactNode][])
                        : []),
                      ...(person.summary.top_areas.length > 0
                        ? ([
                            [
                              t('personen.topAreas'),
                              <div key="areas" className={styles.topAreas}>
                                {person.summary.top_areas.map((a) => (
                                  <Tag key={a.GEBIET_ID}>
                                    {`${a.GEBIET} (${fmt(a.N_BEGEHUNGEN)})`}
                                  </Tag>
                                ))}
                              </div>,
                            ],
                          ] as [string, ReactNode][])
                        : []),
                    ]}
                  />
                </DetailSection>
              ) : null}

              <DetailSection title={t('personen.ascentsHeading', { count: person.begehungen.length })}>
                {person.begehungen.length === 0 ? (
                  <Empty>{t('personen.noAscents')}</Empty>
                ) : (
                  <>
                    <DataTable<PersonBegehung>
                      label={t('personen.ascentsTable')}
                      rows={
                        showAllAscents
                          ? person.begehungen
                          : person.begehungen.slice(0, INITIAL_ASCENT_LIMIT)
                      }
                      rowKey={(b) => b.ID}
                      onRowClick={(b) => onOpenBegehung(b.ID)}
                      columns={[
                        { header: t('col.datum'), cell: (b) => orDash(b.DATUM) },
                        {
                          header: t('col.weg'),
                          cell: (b) => (
                            <>
                              <Link
                                to="/wege"
                                search={{ sel: formatNodeKey('weg', b.WEG_ID) }}
                                className={styles.routeLink}
                                onClick={(e) => e.stopPropagation()}
                              >
                                {orDash(b.WEG)}
                              </Link>
                              {b.VERSUCH ? (
                                <span className={styles.attemptBadge}>{t('begehung.attempt')}</span>
                              ) : null}
                            </>
                          ),
                        },
                        { header: t('col.gipfel'), cell: (b) => orDash(b.GIPFEL) },
                        {
                          header: t('col.grad'),
                          cell: (b) => <Grade grdx={b.GRDX} text={b.GRAD_TEXT} />,
                        },
                        {
                          header: t('col.stil'),
                          cell: (b) => (
                            <>
                              <Tag>{b.ART}</Tag> {b.STIL ? <Tag>{b.STIL}</Tag> : null}
                            </>
                          ),
                        },
                      ]}
                    />
                    {!showAllAscents && person.begehungen.length > INITIAL_ASCENT_LIMIT ? (
                      <div className={styles.showAllWrap}>
                        <button
                          type="button"
                          className={styles.btn}
                          onClick={() => setShowAllAscents(true)}
                        >
                          {t('personen.showAllAscents', { count: fmt(person.begehungen.length) })}
                        </button>
                      </div>
                    ) : null}
                  </>
                )}
              </DetailSection>
            </>
          )
        }
      </QueryView>
    </DetailPanel>
  )
}
