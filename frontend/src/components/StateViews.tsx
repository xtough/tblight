import type { ReactNode } from 'react'
import { Button } from 'react-aria-components'
import { ApiError } from '../api/client.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import styles from './StateViews.module.css'

export function Loading({ label }: { label?: string }) {
  const { t } = useI18n()
  return (
    <output className={styles.loading}>{label ?? t('state.loading')}</output>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className={styles.empty}>{children}</div>
}

/** UI-language description of a failed request; backend details are kept verbatim. */
export function describeError(error: unknown, t: I18n['t']): string {
  if (error instanceof ApiError) {
    const detail = typeof error.detail === 'string' && error.detail ? `: ${error.detail}` : ''
    return `${t('state.serverError', { status: error.status })}${detail}`
  }
  if (error instanceof Error && error.message) return t('state.networkError', { message: error.message })
  return t('state.unknownError')
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const { t } = useI18n()
  return (
    <div className={styles.error} role="alert">
      <p>{t('state.loadFailed', { reason: describeError(error, t) })}</p>
      <Button className={styles.retry} onPress={onRetry}>
        {t('state.retry')}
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
