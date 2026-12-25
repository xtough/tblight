import type { BreadcrumbSegment } from '../domain/hierarchy.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './HierarchyBreadcrumb.module.css'

interface Props {
  segments: BreadcrumbSegment[]
  onSelect: (segment: BreadcrumbSegment) => void
}

export function HierarchyBreadcrumb({ segments, onSelect }: Props) {
  const { t } = useI18n()
  return (
    <nav className={styles.breadcrumb} aria-label={t('hierarchy.breadcrumb')}>
      <ol className={styles.list}>
        {segments.map((seg, idx) => (
          <li key={seg.key ?? seg.level} className={styles.item}>
            {idx > 0 ? (
              <span className={styles.sep} aria-hidden="true">
                ›
              </span>
            ) : null}
            {seg.active ? (
              <strong className={styles.current} aria-current="page">
                {seg.label}
              </strong>
            ) : (
              <button type="button" className={styles.link} onClick={() => onSelect(seg)}>
                {seg.label}
              </button>
            )}
          </li>
        ))}
      </ol>
    </nav>
  )
}
