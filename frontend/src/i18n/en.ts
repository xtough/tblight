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

  'count.gipfel.one': '{count} summit',
  'count.gipfel.other': '{count} summits',
  'count.wege.one': '{count} route',
  'count.wege.other': '{count} routes',

  'filter.search': 'Search',
  'filter.region': 'Region',
  'filter.allRegions': 'All regions',

  'col.gipfel': 'Summit',
  'col.typ': 'Type',
  'col.routen': 'Routes',
  'col.begehungen': 'Ascents',
  'col.weg': 'Route',
  'col.grad': 'Grade',
  'col.begehungenShort': 'Asc.',

  'detail.note': 'Note',

  'gebiete.searchPlaceholder': 'Area or summit…',
  'gebiete.empty': 'No areas found.',
  'gipfelList.breadcrumb': 'Breadcrumb',
  'gipfelList.root': 'Areas',
  'gipfelList.table': 'Summits',
  'gipfel.title': 'Summit',
  'gipfel.height': 'Height {height} m',
  'gipfel.notFound': 'Summit not found.',
  'gipfel.routes': 'Routes ({count})',
  'gipfel.routesTable': 'Routes of the summit',
}
