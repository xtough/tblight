import { de, type MessageKey } from './de.ts'
import { en } from './en.ts'

export type Lang = 'de' | 'en'
export type MessageVars = Record<string, string | number>

export const FALLBACK_LANG: Lang = 'de'
export const STORAGE_KEY = 'tb.lang'

/** BCP 47 locale used for number formatting and React Aria widgets. */
export const LOCALES: Record<Lang, string> = { de: 'de-DE', en: 'en-US' }

const CATALOGS: Record<Lang, Record<MessageKey, string>> = { de, en }

export function isLang(value: unknown): value is Lang {
  return value === 'de' || value === 'en'
}

/**
 * Language on startup: a remembered choice wins, then the first browser preference whose
 * primary subtag is supported, then German.
 */
export function resolveInitialLang(stored: string | null, preferred: readonly string[]): Lang {
  if (isLang(stored)) return stored
  for (const tag of preferred) {
    const primary = tag.split('-')[0]?.toLowerCase()
    if (isLang(primary)) return primary
  }
  return FALLBACK_LANG
}

/** Replaces `{name}` placeholders; unknown placeholders are left as they are. */
export function interpolate(template: string, vars?: MessageVars): string {
  if (!vars) return template
  return template.replace(/\{(\w+)\}/g, (match, name: string) => (name in vars ? String(vars[name]) : match))
}

export function translate(lang: Lang, key: MessageKey, vars?: MessageVars): string {
  return interpolate(CATALOGS[lang][key], vars)
}

type PluralBase<K> = K extends `${infer Base}.one` ? (`${Base}.other` extends MessageKey ? Base : never) : never

/** Base of message keys that exist as both `<base>.one` and `<base>.other`. */
export type PluralKey = PluralBase<MessageKey>

/** Picks the plural form for `count` and passes it, locale-formatted, as `{count}`. */
export function translatePlural(lang: Lang, base: PluralKey, count: number, vars?: MessageVars): string {
  const form = new Intl.PluralRules(LOCALES[lang]).select(count) === 'one' ? 'one' : 'other'
  return translate(lang, `${base}.${form}`, { ...vars, count: count.toLocaleString(LOCALES[lang]) })
}
