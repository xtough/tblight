import { useBlocker } from '@tanstack/react-router'
import { createContext, use, useCallback, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './EditControls.module.css'

interface EditorStatus { dirty: boolean; pending: boolean }
interface Guard {
  report: (status: EditorStatus) => void
  requestDiscard: (action: () => void) => void
  acceptChanges: () => void
}
const EditorGuardContext = createContext<Guard>({ report: () => {}, requestDiscard: (action) => action(), acceptChanges: () => {} })

export function useEditGuard(): Guard { return use(EditorGuardContext) }

export function useEditorGuard(dirty: boolean, pending: boolean): Guard {
  const guard = useEditGuard()
  const { report } = guard
  useLayoutEffect(() => { report({ dirty, pending }); return () => report({ dirty: false, pending: false }) }, [dirty, pending, report])
  return guard
}

export function EditorGuardProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n()
  const [status, setStatus] = useState<EditorStatus>({ dirty: false, pending: false })
  const current = useRef(status)
  const [localAction, setLocalAction] = useState<(() => void) | null>(null)
  const report = useCallback((next: EditorStatus) => { current.current = next; setStatus((old) => old.dirty === next.dirty && old.pending === next.pending ? old : next) }, [])
  const shouldBlock = useCallback(() => current.current.dirty || current.current.pending, [])
  const blocker = useBlocker({ shouldBlockFn: shouldBlock, enableBeforeUnload: shouldBlock, withResolver: true })
  const activeBlocker = useRef(blocker)
  useLayoutEffect(() => { activeBlocker.current = blocker }, [blocker])
  const requestDiscard = useCallback((action: () => void) => {
    if (current.current.dirty || current.current.pending) setLocalAction(() => action)
    else action()
  }, [])
  const acceptChanges = useCallback(() => {
    report({ dirty: false, pending: false })
    setLocalAction(null)
    if (activeBlocker.current.status === 'blocked') activeBlocker.current.reset()
  }, [report])
  const value = useMemo(() => ({ report, requestDiscard, acceptChanges }), [report, requestDiscard, acceptChanges])
  const open = localAction !== null || blocker.status === 'blocked'
  const cancel = () => {
    setLocalAction(null)
    if (blocker.status === 'blocked') blocker.reset()
  }
  const discard = () => {
    if (status.pending) return
    report({ dirty: false, pending: false })
    const action = localAction
    setLocalAction(null)
    if (blocker.status === 'blocked') blocker.proceed()
    action?.()
  }
  return <EditorGuardContext value={value}>
    {children}
    <ModalOverlay className={styles.overlay} isOpen={open} isDismissable onOpenChange={(isOpen) => { if (!isOpen) cancel() }}>
      <Modal><Dialog className={styles.dialog}>
        <Heading slot="title">{t('edit.discardTitle')}</Heading>
        <p>{t(status.pending ? 'edit.waitForSave' : 'edit.discardWarning')}</p>
        <div className={styles.actions}>
          <Button type="button" className={`${styles.button} ${styles.danger}`} isDisabled={status.pending} onPress={discard}>{t('edit.discard')}</Button>
          <Button type="button" className={styles.button} onPress={cancel}>{t('edit.keepEditing')}</Button>
        </div>
      </Dialog></Modal>
    </ModalOverlay>
  </EditorGuardContext>
}
