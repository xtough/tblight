import { Link, Outlet } from '@tanstack/react-router'
import type { MessageKey } from '../i18n/de.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './Layout.module.css'

const TABS: readonly { to: '/gebiete' | '/wege' | '/begehungen' | '/statistik'; label: MessageKey }[] = [
  { to: '/gebiete', label: 'nav.gebiete' },
  { to: '/wege', label: 'nav.wege' },
  { to: '/begehungen', label: 'nav.begehungen' },
  { to: '/statistik', label: 'nav.statistik' },
]

export function NavTabs() {
  const { t } = useI18n()
  return (
    <nav className={styles.nav} aria-label={t('nav.label')}>
      {TABS.map((tab) => (
        <Link key={tab.to} to={tab.to} className={styles.tab} activeProps={{ className: `${styles.tab} ${styles.active}` }}>
          {t(tab.label)}
        </Link>
      ))}
    </nav>
  )
}

export function Layout() {
  const { t } = useI18n()
  return (
    <>
      <header className={styles.header}>
        <h1 className={styles.brand}>
          Tourenbuch 6 <span>{t('app.subtitle')}</span>
        </h1>
        <NavTabs />
      </header>
      <main className={styles.main}>
        <Outlet />
      </main>
    </>
  )
}
