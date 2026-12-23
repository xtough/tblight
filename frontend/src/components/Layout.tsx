import { Link, Outlet } from '@tanstack/react-router'
import styles from './Layout.module.css'

const TABS = [
  { to: '/gebiete', label: 'Gebiete & Gipfel' },
  { to: '/wege', label: 'Wege' },
  { to: '/begehungen', label: 'Begehungen' },
  { to: '/statistik', label: 'Statistik' },
] as const

export function NavTabs() {
  return (
    <nav className={styles.nav} aria-label="Hauptnavigation">
      {TABS.map((tab) => (
        <Link key={tab.to} to={tab.to} className={styles.tab} activeProps={{ className: `${styles.tab} ${styles.active}` }}>
          {tab.label}
        </Link>
      ))}
    </nav>
  )
}

export function Layout() {
  return (
    <>
      <header className={styles.header}>
        <h1 className={styles.brand}>
          Tourenbuch 6 <span>Klettertagebuch</span>
        </h1>
        <NavTabs />
      </header>
      <main className={styles.main}>
        <Outlet />
      </main>
    </>
  )
}
