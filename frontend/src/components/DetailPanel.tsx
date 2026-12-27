import { useRouter, useRouterState } from '@tanstack/react-router'
import { useSyncExternalStore, type ReactNode } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './DetailPanel.module.css'
import { useEditGuard } from './EditorGuard.tsx'

const WIDE_MEDIA_QUERY = '(min-width: 960px)'

function subscribeWideViewport(onChange: () => void): () => void {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return () => {}
  const mql = window.matchMedia(WIDE_MEDIA_QUERY)
  mql.addEventListener('change', onChange)
  return () => mql.removeEventListener('change', onChange)
}

function getWideViewportSnapshot(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return true
  return window.matchMedia(WIDE_MEDIA_QUERY).matches
}

export function useIsWideViewport(): boolean {
  return useSyncExternalStore(subscribeWideViewport, getWideViewportSnapshot, () => true)
}

declare module '@tanstack/history' {
  interface HistoryState {
    /** Search-param key of the detail panel opened by the navigation that created this entry. */
    tbPanel?: string
  }
}

/**
 * Detail-panel state bound to a URL search param (e.g. `?weg=123`).
 * Opening pushes a history entry, so browser back closes the panel.
 */
export function usePanelParam(key: string) {
  const router = useRouter()
  const location = useRouterState({ select: (s) => s.location })
  const raw = (location.search as Record<string, unknown>)[key]
  const id = typeof raw === 'number' ? raw : undefined

  const open = (value: number) => {
    void router.navigate({
      to: '.',
      search: ((prev: Record<string, unknown>) => ({ ...prev, [key]: value })) as never,
      state: { tbPanel: key } as never,
    })
  }

  const close = () => {
    if (location.state.tbPanel === key) {
      router.history.back()
      return
    }
    void router.navigate({
      to: '.',
      search: ((prev: Record<string, unknown>) => ({ ...prev, [key]: undefined })) as never,
      replace: true,
    })
  }

  return { id, open, close }
}

export type DetailPanelMode = 'modal' | 'inline' | 'responsive'

interface DetailPanelProps {
  isOpen: boolean
  onClose: () => void
  title: ReactNode
  subtitle?: ReactNode
  mode?: DetailPanelMode
  actions?: ReactNode
  children: ReactNode
}

export function DetailPanel({ isOpen, onClose, title, subtitle, mode = 'modal', actions, children }: DetailPanelProps) {
  const { t } = useI18n()
  const isWide = useIsWideViewport()
  const guard = useEditGuard()
  const close = () => guard.requestDiscard(onClose)
  const renderInline = mode === 'inline' || (mode === 'responsive' && isWide)

  if (!isOpen) return null

  if (renderInline) {
    return (
      <aside className={styles.inlinePanel} aria-label={typeof title === 'string' ? title : undefined}>
        <div className={styles.dialog}>
          <Button className={styles.close} onPress={close} aria-label={t('panel.close')}>
            ✕
          </Button>
          <h2 className={styles.title}>{title}</h2>
          {subtitle ? <div className={styles.sub}>{subtitle}</div> : null}
          {actions}
          {children}
        </div>
      </aside>
    )
  }

  return (
    <ModalOverlay
      className={styles.overlay}
      isOpen={isOpen}
      isDismissable
      onOpenChange={(open) => {
        if (!open) close()
      }}
    >
      <Modal className={styles.panel}>
        <Dialog className={styles.dialog}>
          <Button className={styles.close} onPress={close} aria-label={t('panel.close')}>
            ✕
          </Button>
          <Heading slot="title" className={styles.title}>
            {title}
          </Heading>
          {subtitle ? <div className={styles.sub}>{subtitle}</div> : null}
          {actions}
          {children}
        </Dialog>
      </Modal>
    </ModalOverlay>
  )
}

export function DetailSection({ title, children }: { title?: ReactNode; children: ReactNode }) {
  return (
    <section className={styles.section}>
      {title ? <h3>{title}</h3> : null}
      {children}
    </section>
  )
}

export function KeyValue({ items }: { items: [label: string, value: ReactNode][] }) {
  return (
    <dl className={styles.kv}>
      {items.map(([label, value]) => (
        <div key={label} className={styles.kvRow}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}
