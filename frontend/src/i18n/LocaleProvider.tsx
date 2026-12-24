import { createContext, use, useEffect, useState, type ReactNode } from 'react'
import { I18nProvider } from 'react-aria-components'
import type { MessageKey } from './de.ts'
import {
  FALLBACK_LANG,
  LOCALES,
  STORAGE_KEY,
  resolveInitialLang,
  translate,
  translatePlural,
  type Lang,
  type MessageVars,
  type PluralKey,
} from './lang.ts'

export interface I18n {
  lang: Lang
  /** BCP 47 locale of `lang`, for `Intl` formatting. */
  locale: string
  setLang: (lang: Lang) => void
  t: (key: MessageKey, vars?: MessageVars) => string
  /** Plural-aware message: `tn('count.wege', 1)` -> "1 Weg". */
  tn: (base: PluralKey, count: number, vars?: MessageVars) => string
}

function i18nFor(lang: Lang, setLang: (lang: Lang) => void): I18n {
  return {
    lang,
    locale: LOCALES[lang],
    setLang,
    t: (key, vars) => translate(lang, key, vars),
    tn: (base, count, vars) => translatePlural(lang, base, count, vars),
  }
}

// Components rendered without a provider (e.g. in isolated tests) get German.
const I18nContext = createContext<I18n>(i18nFor(FALLBACK_LANG, () => {}))

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

function writeStored(lang: Lang) {
  try {
    localStorage.setItem(STORAGE_KEY, lang)
  } catch {
    // Storage unavailable (e.g. disabled cookies): the choice lasts for this page only.
  }
}

/** Owns the UI language; `initialLang` skips detection (used by tests). */
export function LocaleProvider({ initialLang, children }: { initialLang?: Lang; children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => initialLang ?? resolveInitialLang(readStored(), navigator.languages ?? []))

  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])

  const setLang = (next: Lang) => {
    writeStored(next)
    setLangState(next)
  }

  return (
    <I18nContext value={i18nFor(lang, setLang)}>
      <I18nProvider locale={LOCALES[lang]}>{children}</I18nProvider>
    </I18nContext>
  )
}

export function useI18n(): I18n {
  return use(I18nContext)
}
