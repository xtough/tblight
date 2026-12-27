import { Link, Outlet } from '@tanstack/react-router'
import { ToggleButton, ToggleButtonGroup } from 'react-aria-components'
import type { MessageKey } from '../i18n/de.ts'
import { isLang, type Lang } from '../i18n/lang.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './Layout.module.css'
import { EditorGuardProvider } from './EditorGuard.tsx'
import { AscentSessionProvider } from './AscentSession.tsx'

const TABS: readonly {
  to: '/wege' | '/begehungen' | '/personen' | '/statistik' | '/datenbank'
  label: MessageKey
}[] = [
  { to: '/wege', label: 'nav.wege' },
  { to: '/begehungen', label: 'nav.begehungen' },
  { to: '/personen', label: 'nav.personen' },
  { to: '/statistik', label: 'nav.statistik' },
  { to: '/datenbank', label: 'nav.datenbank' },
]

// Language names are endonyms, so they are the same in every UI language.
const LANGUAGES: readonly { id: Lang; short: string; name: string }[] = [
  { id: 'de', short: 'DE', name: 'Deutsch' },
  { id: 'en', short: 'EN', name: 'English' },
]

export function LanguageSwitch() {
  const { lang, setLang, t } = useI18n()
  return (
    <ToggleButtonGroup
      className={styles.langSwitch}
      aria-label={t('lang.label')}
      selectionMode="single"
      disallowEmptySelection
      selectedKeys={[lang]}
      onSelectionChange={(keys) => {
        const [next] = keys
        if (isLang(next)) setLang(next)
      }}
    >
      {LANGUAGES.map((l) => (
        <ToggleButton key={l.id} id={l.id} lang={l.id} aria-label={l.name} className={styles.langButton}>
          {l.short}
        </ToggleButton>
      ))}
    </ToggleButtonGroup>
  )
}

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
    <AscentSessionProvider><EditorGuardProvider>
      <header className={styles.header}>
        <h1 className={styles.brand}>
          Tourenbuch light <span>{t('app.subtitle')}</span>
        </h1>
        <NavTabs />
        <LanguageSwitch />
      </header>
      <main className={styles.main}>
        <Outlet />
      </main>
    </EditorGuardProvider></AscentSessionProvider>
  )
}
