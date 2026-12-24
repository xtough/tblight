import type { MessageKey } from './de.ts'

/** English UI messages. Typed against the German catalog, so missing or extra keys fail the typecheck. */
export const en: Record<MessageKey, string> = {
  'app.subtitle': 'Climbing logbook',
  'lang.label': 'Language',
  'nav.label': 'Main navigation',
  'nav.gebiete': 'Areas & summits',
  'nav.wege': 'Routes',
  'nav.begehungen': 'Ascents',
  'nav.statistik': 'Statistics',

  'state.loading': 'Loading…',
  'state.loadFailed': 'Data could not be loaded ({reason}).',
  'state.serverError': 'Server error {status}',
  'state.networkError': 'Connection error: {message}',
  'state.unknownError': 'Unknown error',
  'state.retry': 'Try again',
  'state.pageNotFound': 'Page not found.',

  'pager.label': 'Pages',
  'pager.total': '{count} entries',
  'pager.prev': 'Previous page',
  'pager.next': 'Next page',
  'panel.close': 'Close',

  'quality.veryPoor': 'very poor',
  'quality.poor': 'poor',
  'quality.average': 'average',
  'quality.good': 'good',
  'quality.veryGood': 'very good',
  'quality.outstanding': 'outstanding',
}
