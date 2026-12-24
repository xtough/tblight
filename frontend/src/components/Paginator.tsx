import { Button } from 'react-aria-components'
import { formatCount } from '../domain/format.ts'
import { clampPage, pageCount, pageWindow } from '../domain/pagination.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './Paginator.module.css'

interface PaginatorProps {
  total: number
  page: number
  pageSize: number
  onPage: (page: number) => void
}

export function Paginator({ total, page, pageSize, onPage }: PaginatorProps) {
  const { t, locale } = useI18n()
  const pages = pageCount(total, pageSize)
  if (pages <= 1) return null
  const current = clampPage(page, pages)

  return (
    <nav className={styles.pagination} aria-label={t('pager.label')}>
      <span>{t('pager.total', { count: formatCount(total, locale) })}</span>
      <Button className={styles.btn} isDisabled={current === 1} onPress={() => onPage(current - 1)} aria-label={t('pager.prev')}>
        ‹
      </Button>
      {pageWindow(current, pages).map((p) => (
        <Button
          key={p}
          className={p === current ? `${styles.btn} ${styles.current}` : styles.btn}
          onPress={() => onPage(p)}
          aria-current={p === current ? 'page' : undefined}
        >
          {p}
        </Button>
      ))}
      <Button className={styles.btn} isDisabled={current === pages} onPress={() => onPage(current + 1)} aria-label={t('pager.next')}>
        ›
      </Button>
    </nav>
  )
}
