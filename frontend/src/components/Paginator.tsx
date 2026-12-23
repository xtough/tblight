import { Button } from 'react-aria-components'
import { formatCount } from '../domain/format.ts'
import { clampPage, pageCount, pageWindow } from '../domain/pagination.ts'
import styles from './Paginator.module.css'

interface PaginatorProps {
  total: number
  page: number
  pageSize: number
  onPage: (page: number) => void
}

export function Paginator({ total, page, pageSize, onPage }: PaginatorProps) {
  const pages = pageCount(total, pageSize)
  if (pages <= 1) return null
  const current = clampPage(page, pages)

  return (
    <nav className={styles.pagination} aria-label="Seiten">
      <span>{formatCount(total)} Einträge</span>
      <Button className={styles.btn} isDisabled={current === 1} onPress={() => onPage(current - 1)} aria-label="Vorherige Seite">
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
      <Button className={styles.btn} isDisabled={current === pages} onPress={() => onPage(current + 1)} aria-label="Nächste Seite">
        ›
      </Button>
    </nav>
  )
}
