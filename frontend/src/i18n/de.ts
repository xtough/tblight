/** German UI messages: the source catalog. Every other language must provide the same keys. */
export const de = {
  'app.subtitle': 'Klettertagebuch',
  'lang.label': 'Sprache',
  'nav.label': 'Hauptnavigation',
  'nav.gebiete': 'Gebiete & Gipfel',
  'nav.wege': 'Wege',
  'nav.begehungen': 'Begehungen',
  'nav.statistik': 'Statistik',

  'state.loading': 'Lade…',
  'state.loadFailed': 'Daten konnten nicht geladen werden ({reason}).',
  'state.serverError': 'Serverfehler {status}',
  'state.networkError': 'Verbindungsfehler: {message}',
  'state.unknownError': 'Unbekannter Fehler',
  'state.retry': 'Erneut versuchen',
  'state.pageNotFound': 'Seite nicht gefunden.',

  'pager.label': 'Seiten',
  'pager.total': '{count} Einträge',
  'pager.prev': 'Vorherige Seite',
  'pager.next': 'Nächste Seite',
  'panel.close': 'Schließen',
} as const

export type MessageKey = keyof typeof de
