import { useState } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import { dependencyWarning, mutationErrorDetail, type DependencyWarning } from '../api/mutation-errors.ts'
import { formatCount } from '../domain/format.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './EditControls.module.css'
import { useEditGuard, useEditorGuard } from './EditorGuard.tsx'

export function EditorError({ error }: { error: unknown }) {
  const { t } = useI18n()
  const detail = error instanceof RangeError && error.message === 'invalidNumber' ? t('edit.invalidNumber')
    : error instanceof RangeError && error.message === 'invalidRecurringDate' ? t('edit.invalidRecurringDate') : mutationErrorDetail(error)
  return error == null ? null : <p className={styles.error} role="alert">{detail ?? t('state.unknownError')}</p>
}

export function EditorChoice({ label, value, options, onChange, required = false, name }: { label: string; value: string; options: { id: number; label: string }[]; onChange: (value: string) => void; required?: boolean; name?: string }) {
  const { t } = useI18n()
  return <label className={styles.field}>{label}<select name={name} required={required} value={value} onChange={(e) => onChange(e.target.value)}>
    <option value="">{t('edit.none')}</option>
    {value !== '' && !options.some((option) => String(option.id) === value) ? <option value={value}>#{value}</option> : null}
    {options.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
  </select></label>
}

export function EditorActions({ isPending, onCancel }: { isPending: boolean; onCancel: () => void }) {
  const { t } = useI18n()
  const guard = useEditGuard()
  return <div className={styles.actions}>
    <Button type="submit" className={`${styles.button} ${styles.primary}`} isDisabled={isPending}>{t(isPending ? 'edit.saving' : 'edit.save')}</Button>
    <Button type="button" className={styles.button} isDisabled={isPending} onPress={() => guard.requestDiscard(onCancel)}>{t('edit.cancel')}</Button>
  </div>
}

export function DeleteControl({ name, onDelete, onDeleted }: {
  name: string
  onDelete: (force: boolean) => Promise<unknown>
  onDeleted: () => void
}) {
  const { t, locale } = useI18n()
  const [stage, setStage] = useState<'closed' | 'confirm' | 'dependencies'>('closed')
  const [warning, setWarning] = useState<DependencyWarning | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [pending, setPending] = useState(false)
  const guard = useEditorGuard(false, pending)
  const close = () => {
    if (pending) return
    setStage('closed')
    setWarning(null)
    setError(null)
  }
  const remove = async (force: boolean) => {
    setPending(true)
    setError(null)
    try {
      await onDelete(force)
      guard.acceptChanges()
      setStage('closed')
      onDeleted()
    } catch (failure) {
      const dependencies = dependencyWarning(failure)
      if (dependencies) {
        setWarning(dependencies)
        setStage('dependencies')
      } else setError(failure)
    } finally {
      setPending(false)
    }
  }
  return <>
    <Button type="button" className={`${styles.button} ${styles.danger}`} onPress={() => setStage('confirm')}>{t('edit.delete')}</Button>
    <ModalOverlay className={styles.overlay} isOpen={stage !== 'closed'} isDismissable={!pending} isKeyboardDismissDisabled={pending} onOpenChange={(open) => { if (!open) close() }}>
      <Modal><Dialog className={styles.dialog}>
        <Heading slot="title">{t('edit.deleteTitle')}</Heading>
        <p>{t('edit.confirmDelete', { name })}</p>
        {warning ? <>
          <p>{t(warning.blocked ? 'edit.deleteBlocked' : 'edit.dependencyWarning')}</p>
          <dl className={styles.dependencies}>{Object.entries(warning.counts).map(([table, count]) => <div key={table}><dt>{table}</dt><dd>{formatCount(count, locale)}</dd></div>)}</dl>
          {warning.message ? <p>{warning.message}</p> : null}
        </> : null}
        <EditorError error={error} />
        <div className={styles.actions}>
          <Button type="button" className={`${styles.button} ${styles.danger}`} isDisabled={pending || warning?.blocked === true} onPress={() => { void remove(stage === 'dependencies') }}>
            {t(pending ? 'edit.deleting' : stage === 'dependencies' ? 'edit.confirmCascade' : 'edit.confirmDeleteAction')}
          </Button>
          <Button type="button" className={styles.button} isDisabled={pending} onPress={close}>{t('edit.cancel')}</Button>
        </div>
      </Dialog></Modal>
    </ModalOverlay>
  </>
}
