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

  'quality.veryPoor': 'sehr schlecht',
  'quality.poor': 'schlecht',
  'quality.average': 'mittel',
  'quality.good': 'gut',
  'quality.veryGood': 'sehr gut',
  'quality.outstanding': 'herausragend',

  'count.gipfel.one': '{count} Gipfel',
  'count.gipfel.other': '{count} Gipfel',
  'count.wege.one': '{count} Weg',
  'count.wege.other': '{count} Wege',

  'filter.search': 'Suche',
  'filter.region': 'Region',
  'filter.allRegions': 'Alle Regionen',

  'col.gipfel': 'Gipfel',
  'col.typ': 'Typ',
  'col.routen': 'Routen',
  'col.begehungen': 'Begehungen',
  'col.weg': 'Weg',
  'col.grad': 'Grad',
  'col.begehungenShort': 'Begeh.',

  'detail.note': 'Notiz',

  'gebiete.searchPlaceholder': 'Gebiet oder Gipfel…',
  'gebiete.empty': 'Keine Gebiete gefunden.',
  'gipfelList.breadcrumb': 'Pfad',
  'gipfelList.root': 'Gebiete',
  'gipfelList.table': 'Gipfel',
  'gipfel.title': 'Gipfel',
  'gipfel.height': '{height} m Höhe',
  'gipfel.notFound': 'Gipfel nicht gefunden.',
  'gipfel.routes': 'Routen ({count})',
  'gipfel.routesTable': 'Routen des Gipfels',
} as const

export type MessageKey = keyof typeof de
