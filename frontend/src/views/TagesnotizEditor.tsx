import { useId, useLayoutEffect, useState, type FormEvent } from 'react'
import { ApiError } from '../api/client.ts'
import { useCreateTagesnotiz, useDeleteTagesnotiz, useUpdateTagesnotiz } from '../api/queries.ts'
import type { Tagesnotiz } from '../api/types.ts'
import { DetailSection } from '../components/DetailPanel.tsx'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import styles from './TagesnotizEditor.module.css'
import { EditorForm, rejectEditorField } from '../components/EditorForm.tsx'
import { useEditorGuard } from '../components/EditorGuard.tsx'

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

interface EditorFormProps {
  initialTitle: string
  initialText: string
  initialPrivate: boolean
  isPending: boolean
  error: string | null
  onSubmit: (values: { title: string; text: string; isPrivate: boolean }) => void
  onCancel: () => void
}

function NoteForm({
  initialTitle,
  initialText,
  initialPrivate,
  isPending,
  error,
  onSubmit,
  onCancel,
}: EditorFormProps) {
  const { t } = useI18n()
  const titleId = useId()
  const textId = useId()
  const [title, setTitle] = useState(initialTitle)
  const [text, setText] = useState(initialText)
  const [isPrivate, setIsPrivate] = useState(initialPrivate)
  const guard = useEditorGuard(title !== initialTitle || text !== initialText || isPrivate !== initialPrivate, isPending)

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (!title.trim() && !text.trim()) {
      rejectEditorField(e.currentTarget, 'title', t('tagesnotiz.emptyValidation'))
      return
    }
    onSubmit({ title, text, isPrivate })
  }

  return (
    <EditorForm className={styles.form} onSubmit={handleSubmit}>
      <label className={styles.field} htmlFor={titleId}>
        <span>{t('tagesnotiz.titleLabel')}</span>
        <input
          id={titleId}
          name="title"
          type="text"
          className={styles.input}
          placeholder={t('tagesnotiz.titlePlaceholder')}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </label>

      <label className={styles.field} htmlFor={textId}>
        <span>{t('tagesnotiz.textLabel')}</span>
        <textarea
          id={textId}
          className={styles.textarea}
          placeholder={t('tagesnotiz.textPlaceholder')}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </label>

      <label className={styles.checkboxLabel}>
        <input type="checkbox" checked={isPrivate} onChange={(e) => setIsPrivate(e.target.checked)} />
        <span>{t('tagesnotiz.privateLabel')}</span>
      </label>

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.actions}>
        <button type="submit" className={`${styles.btn} ${styles.btnPrimary}`} disabled={isPending}>
          {isPending ? t('tagesnotiz.saving') : t('tagesnotiz.save')}
        </button>
        <button type="button" className={styles.btn} onClick={() => guard.requestDiscard(onCancel)} disabled={isPending}>
          {t('tagesnotiz.cancel')}
        </button>
      </div>
    </EditorForm>
  )
}

export function TagesnotizEditor({
  datum,
  notes,
  canEdit,
  onEditingChange,
}: {
  datum: string
  notes: Tagesnotiz[]
  canEdit: boolean
  onEditingChange?: (editing: boolean) => void
}) {
  const { t } = useI18n()
  const createMutation = useCreateTagesnotiz()
  const updateMutation = useUpdateTagesnotiz()
  const deleteMutation = useDeleteTagesnotiz()

  const [adding, setAdding] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  useLayoutEffect(() => {
    onEditingChange?.(adding || editingId !== null)
    return () => onEditingChange?.(false)
  }, [adding, editingId, onEditingChange])

  if (!canEdit && notes.length === 0) return null

  const handleCreate = (values: { title: string; text: string; isPrivate: boolean }) => {
    setActionError(null)
    createMutation.mutate(
      {
        DATUM: datum,
        TITEL: values.title.trim() || null,
        NOTIZ: values.text.trim() || null,
        PRIVAT: values.isPrivate ? 'T' : 'F',
      },
      {
        onSuccess: () => setAdding(false),
        onError: (err) => setActionError(t('tagesnotiz.saveFailed', { reason: errorReason(err, t) })),
      },
    )
  }

  const handleUpdate = (id: number, values: { title: string; text: string; isPrivate: boolean }) => {
    setActionError(null)
    updateMutation.mutate(
      {
        id,
        payload: {
          TITEL: values.title.trim() || null,
          NOTIZ: values.text.trim() || null,
          PRIVAT: values.isPrivate ? 'T' : 'F',
        },
      },
      {
        onSuccess: () => setEditingId(null),
        onError: (err) => setActionError(t('tagesnotiz.saveFailed', { reason: errorReason(err, t) })),
      },
    )
  }

  const handleDelete = (id: number) => {
    setActionError(null)
    deleteMutation.mutate(id, {
      onSuccess: () => setConfirmDeleteId(null),
      onError: (err) => setActionError(t('tagesnotiz.deleteFailed', { reason: errorReason(err, t) })),
    })
  }

  return (
    <DetailSection title={t('tagesnotiz.heading')}>
      <div className={styles.list}>
        {notes.length === 0 && !adding ? <p className={styles.empty}>{t('tagesnotiz.empty')}</p> : null}

        {notes.map((note) =>
          editingId === note.ID ? (
            <NoteForm
              key={note.ID}
              initialTitle={note.TITEL ?? ''}
              initialText={note.NOTIZ ?? ''}
              initialPrivate={note.PRIVAT === 'T'}
              isPending={updateMutation.isPending}
              error={actionError}
              onSubmit={(vals) => handleUpdate(note.ID, vals)}
              onCancel={() => {
                setEditingId(null)
                setActionError(null)
              }}
            />
          ) : (
            <div key={note.ID} className={styles.card}>
              {note.TITEL || note.PRIVAT === 'T' ? (
                <div className={styles.cardHeader}>
                  {note.TITEL ? <span className={styles.cardTitle}>{note.TITEL}</span> : null}
                  {note.PRIVAT === 'T' ? <span className="tag">{t('tagesnotiz.privateBadge')}</span> : null}
                </div>
              ) : null}
              {note.NOTIZ ? <p className={styles.cardBody}>{note.NOTIZ}</p> : null}
              {canEdit ? (
                <div className={styles.actions}>
                  {confirmDeleteId === note.ID ? (
                    <>
                      <span className={styles.confirmText}>{t('tagesnotiz.confirmDelete')}</span>
                      <button
                        type="button"
                        className={`${styles.btn} ${styles.btnDanger}`}
                        disabled={deleteMutation.isPending}
                        onClick={() => handleDelete(note.ID)}
                      >
                        {t('tagesnotiz.delete')}
                      </button>
                      <button
                        type="button"
                        className={styles.btn}
                        disabled={deleteMutation.isPending}
                        onClick={() => {
                          setConfirmDeleteId(null)
                          setActionError(null)
                        }}
                      >
                        {t('tagesnotiz.cancel')}
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        className={styles.btn}
                        onClick={() => {
                          setAdding(false)
                          setConfirmDeleteId(null)
                          setActionError(null)
                          setEditingId(note.ID)
                        }}
                      >
                        {t('tagesnotiz.edit')}
                      </button>
                      <button
                        type="button"
                        className={`${styles.btn} ${styles.btnDanger}`}
                        onClick={() => {
                          setActionError(null)
                          setConfirmDeleteId(note.ID)
                        }}
                      >
                        {t('tagesnotiz.delete')}
                      </button>
                    </>
                  )}
                </div>
              ) : null}
              {confirmDeleteId === note.ID && actionError ? (
                <p className={styles.error} role="alert">
                  {actionError}
                </p>
              ) : null}
            </div>
          ),
        )}

        {canEdit && adding ? (
          <NoteForm
            initialTitle=""
            initialText=""
            initialPrivate={false}
            isPending={createMutation.isPending}
            error={actionError}
            onSubmit={handleCreate}
            onCancel={() => {
              setAdding(false)
              setActionError(null)
            }}
          />
        ) : null}

        {canEdit && !adding && editingId === null ? (
          <div>
            <button
              type="button"
              className={styles.btn}
              onClick={() => {
                setActionError(null)
                setConfirmDeleteId(null)
                setAdding(true)
              }}
            >
              {t('tagesnotiz.add')}
            </button>
          </div>
        ) : null}
      </div>
    </DetailSection>
  )
}
