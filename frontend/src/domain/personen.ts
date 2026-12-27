import type { Person } from '../api/types.ts'
import type { PersonenSort } from './search.ts'

export function personMatchesQuery(
  person: Pick<Person, 'NAME' | 'VORNAME' | 'SPITZNAME'>,
  query?: string,
): boolean {
  const needle = query?.trim().toLowerCase()
  if (!needle) return true
  const first = (person.VORNAME ?? '').trim()
  const last = (person.NAME ?? '').trim()
  const nick = (person.SPITZNAME ?? '').trim()
  const haystacks = [first, last, nick, `${first} ${last}`.trim(), `${last}, ${first}`.trim()]
  return haystacks.some((h) => h.toLowerCase().includes(needle))
}

function compareByName(a: Person, b: Person, locale: string): number {
  const lastCmp = (a.NAME ?? '').localeCompare(b.NAME ?? '', locale, { sensitivity: 'base' })
  if (lastCmp !== 0) return lastCmp
  const firstCmp = (a.VORNAME ?? '').localeCompare(b.VORNAME ?? '', locale, { sensitivity: 'base' })
  if (firstCmp !== 0) return firstCmp
  return a.ID - b.ID
}

export function filterAndSortPersonen(
  items: readonly Person[],
  options: {
    query?: string
    partnersOnly?: boolean
    sort?: PersonenSort
    locale?: string
  } = {},
): Person[] {
  const { query, partnersOnly = false, sort = 'name', locale = 'de' } = options
  const filtered = items.filter(
    (p) => (!partnersOnly || p.IS_SEILPARTNER) && personMatchesQuery(p, query),
  )

  return filtered.toSorted((a, b) => {
    if (sort === 'count') {
      if (b.N_BEGEHUNGEN !== a.N_BEGEHUNGEN) return b.N_BEGEHUNGEN - a.N_BEGEHUNGEN
      return compareByName(a, b, locale)
    }
    if (sort === 'recent') {
      const aDate = a.LAST_DATUM
      const bDate = b.LAST_DATUM
      if (aDate && bDate && aDate !== bDate) return bDate.localeCompare(aDate)
      if (aDate && !bDate) return -1
      if (!aDate && bDate) return 1
      if (b.N_BEGEHUNGEN !== a.N_BEGEHUNGEN) return b.N_BEGEHUNGEN - a.N_BEGEHUNGEN
      return compareByName(a, b, locale)
    }
    return compareByName(a, b, locale)
  })
}

export function formatPersonListName(person: Pick<Person, 'NAME' | 'VORNAME'>): string {
  const last = person.NAME?.trim() ?? ''
  const first = person.VORNAME?.trim() ?? ''
  if (last && first) return `${last}, ${first}`
  return last || first || '–'
}
