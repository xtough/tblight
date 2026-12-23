import type { ReactNode } from 'react'
import { Button } from 'react-aria-components'
import { ApiError } from '../api/client.ts'
import styles from './StateViews.module.css'

export function Loading({ label = 'Lade…' }: { label?: string }) {
  return (
    <output className={styles.loading}>{label}</output>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className={styles.empty}>{children}</div>
}

function describe(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = typeof error.detail === 'string' && error.detail ? `: ${error.detail}` : ''
    return `Serverfehler ${error.status}${detail}`
  }
  if (error instanceof Error && error.message) return `Verbindungsfehler: ${error.message}`
  return 'Unbekannter Fehler'
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  return (
    <div className={styles.error} role="alert">
      <p>Daten konnten nicht geladen werden ({describe(error)}).</p>
      <Button className={styles.retry} onPress={onRetry}>
        Erneut versuchen
      </Button>
    </div>
  )
}

interface QueryLike<T> {
  data: T | undefined
  error: unknown
  isPending: boolean
  isError: boolean
  refetch: () => unknown
}

/** Renders loading and error states of a query and its data once available. */
export function QueryView<T>({ query, children }: { query: QueryLike<T>; children: (data: T) => ReactNode }) {
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />
  if (query.isPending || query.data === undefined) return <Loading />
  return <>{children(query.data)}</>
}
