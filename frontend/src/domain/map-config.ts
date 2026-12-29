// Framework-free basemap configuration, URL validation, and browser-local storage persistence.

import type { SummitMapStatus } from '../api/types.ts'

export const MAP_CONFIG_STORAGE_KEY = 'tb.map.config'

export const SUMMIT_STATUS_COLORS: Record<SummitMapStatus, string> = {
  led: '#e94560',
  follow: '#3b82f6',
  attempt: '#f5a623',
  climbed: '#4caf50',
  unclimbed: '#8a8a9a',
}

export type BasemapPreset = 'openfreemap' | 'topplusopen' | 'mapy-outdoor' | 'custom-xyz'
export type OpenFreeMapStyle = 'liberty' | 'bright' | 'positron' | 'fiord'

export const OPENFREEMAP_STYLES: readonly OpenFreeMapStyle[] = [
  'liberty',
  'bright',
  'positron',
  'fiord',
] as const

export interface MapConfig {
  preset: BasemapPreset
  openFreeMapStyle: OpenFreeMapStyle
  mapyApiKey: string
  mapyRetina: boolean
  customUrl: string
  customAttribution: string
}

export const DEFAULT_MAP_CONFIG: MapConfig = {
  preset: 'openfreemap',
  openFreeMapStyle: 'liberty',
  mapyApiKey: '',
  mapyRetina: false,
  customUrl: '',
  customAttribution: '',
}

export type CustomTileUrlError =
  | 'empty'
  | 'unsafe_scheme'
  | 'invalid_url'
  | 'missing_placeholders'

export interface ResolvedVectorBasemap {
  kind: 'vector'
  preset: 'openfreemap'
  styleUrl: string
  attribution: string
}

export interface ResolvedRasterBasemap {
  kind: 'raster'
  preset: Exclude<BasemapPreset, 'openfreemap'>
  tileUrl: string
  tileSize: number
  maxzoom: number
  attribution: string
}

export type ResolvedBasemap = ResolvedVectorBasemap | ResolvedRasterBasemap

const LOCAL_HTTP_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]'])

export function validateCustomTileUrl(raw: string): CustomTileUrlError | null {
  const url = raw.trim()
  if (!url) return 'empty'

  const lower = url.toLowerCase()
  const isHttps = lower.startsWith('https://')
  const isHttp = lower.startsWith('http://')
  if (!isHttps && !isHttp) return 'unsafe_scheme'

  // Replace valid XYZ placeholders before URL parsing so braces do not fail parser checks.
  const probe = url
    .replaceAll('{z}', '0')
    .replaceAll('{x}', '0')
    .replaceAll('{y}', '0')
    .replaceAll('{r}', '')
    .replaceAll('{s}', 'a')

  let parsed: URL
  try {
    parsed = new URL(probe)
  } catch {
    return 'invalid_url'
  }

  if (parsed.protocol === 'http:' && !LOCAL_HTTP_HOSTS.has(parsed.hostname.toLowerCase())) {
    return 'unsafe_scheme'
  }
  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
    return 'unsafe_scheme'
  }

  if (!url.includes('{z}') || !url.includes('{x}') || !url.includes('{y}')) {
    return 'missing_placeholders'
  }

  return null
}

export function isPresetAvailable(preset: BasemapPreset, config: MapConfig): boolean {
  switch (preset) {
    case 'openfreemap':
    case 'topplusopen':
      return true
    case 'mapy-outdoor':
      return config.mapyApiKey.trim().length > 0
    case 'custom-xyz':
      return validateCustomTileUrl(config.customUrl) === null
  }
}

export function resolveActiveBasemap(config: MapConfig): ResolvedBasemap {
  const effectivePreset: BasemapPreset = isPresetAvailable(config.preset, config)
    ? config.preset
    : 'openfreemap'

  if (effectivePreset === 'openfreemap') {
    const style = OPENFREEMAP_STYLES.includes(config.openFreeMapStyle)
      ? config.openFreeMapStyle
      : 'liberty'
    return {
      kind: 'vector',
      preset: 'openfreemap',
      styleUrl: `https://tiles.openfreemap.org/styles/${style}`,
      attribution: '© OpenFreeMap, © OpenMapTiles, © OpenStreetMap contributors',
    }
  }

  if (effectivePreset === 'topplusopen') {
    return {
      kind: 'raster',
      preset: 'topplusopen',
      tileUrl:
        'https://sgx.geodatenzentrum.de/wmts_topplus_open/tile/1.0.0/web/default/WEBMERCATOR/{z}/{y}/{x}.png',
      tileSize: 256,
      maxzoom: 18,
      attribution: '© Bundesamt für Kartographie und Geodäsie (dl-de/by-2-0)',
    }
  }

  if (effectivePreset === 'mapy-outdoor') {
    const sizeSegment = config.mapyRetina ? '256@2x' : '256'
    const key = encodeURIComponent(config.mapyApiKey.trim())
    return {
      kind: 'raster',
      preset: 'mapy-outdoor',
      tileUrl: `https://api.mapy.com/v1/maptiles/outdoor/${sizeSegment}/{z}/{x}/{y}?apikey=${key}`,
      tileSize: 256,
      maxzoom: 19,
      attribution: '© Seznam.cz, a.s., © OpenStreetMap',
    }
  }

  return {
    kind: 'raster',
    preset: 'custom-xyz',
    tileUrl: config.customUrl.trim(),
    tileSize: 256,
    maxzoom: 19,
    attribution: config.customAttribution.trim() || '© Custom tile source',
  }
}

/** Build a MapLibre style specification (string URL for vector styles, inline StyleSpecification for raster XYZ). */
export function buildMapLibreStyle(basemap: ResolvedBasemap): string | {
  version: 8
  sources: Record<string, { type: 'raster'; tiles: string[]; tileSize: number; maxzoom: number; attribution: string }>
  layers: Array<{ id: string; type: 'raster'; source: string }>
} {
  if (basemap.kind === 'vector') {
    return basemap.styleUrl
  }
  return {
    version: 8,
    sources: {
      'raster-basemap': {
        type: 'raster',
        tiles: [basemap.tileUrl],
        tileSize: basemap.tileSize,
        maxzoom: basemap.maxzoom,
        attribution: basemap.attribution,
      },
    },
    layers: [
      {
        id: 'raster-basemap-layer',
        type: 'raster',
        source: 'raster-basemap',
      },
    ],
  }
}

/** Strip query-string secrets (such as `apikey=...`) before displaying or logging any URL. */
export function redactTileUrl(url: string): string {
  return url.replace(/([?&](?:apikey|api_key|key|token)=)[^&\s]+/gi, '$1***')
}

const VALID_PRESETS: ReadonlySet<string> = new Set<BasemapPreset>([
  'openfreemap',
  'topplusopen',
  'mapy-outdoor',
  'custom-xyz',
])

const VALID_OFM_STYLES: ReadonlySet<string> = new Set<OpenFreeMapStyle>(OPENFREEMAP_STYLES)

export function sanitizeMapConfig(raw: unknown): MapConfig {
  if (!raw || typeof raw !== 'object') return { ...DEFAULT_MAP_CONFIG }
  const obj = raw as Record<string, unknown>
  const preset: BasemapPreset =
    typeof obj.preset === 'string' && VALID_PRESETS.has(obj.preset)
      ? (obj.preset as BasemapPreset)
      : DEFAULT_MAP_CONFIG.preset
  const openFreeMapStyle: OpenFreeMapStyle =
    typeof obj.openFreeMapStyle === 'string' && VALID_OFM_STYLES.has(obj.openFreeMapStyle)
      ? (obj.openFreeMapStyle as OpenFreeMapStyle)
      : DEFAULT_MAP_CONFIG.openFreeMapStyle
  const mapyApiKey = typeof obj.mapyApiKey === 'string' ? obj.mapyApiKey.trim() : ''
  const mapyRetina = obj.mapyRetina === true
  const customUrl = typeof obj.customUrl === 'string' ? obj.customUrl.trim() : ''
  const customAttribution =
    typeof obj.customAttribution === 'string' ? obj.customAttribution.trim() : ''

  const candidate: MapConfig = {
    preset,
    openFreeMapStyle,
    mapyApiKey,
    mapyRetina,
    customUrl,
    customAttribution,
  }
  if (!isPresetAvailable(candidate.preset, candidate)) {
    candidate.preset = 'openfreemap'
  }
  return candidate
}

function getDefaultStorage(): Storage | null {
  try {
    return typeof localStorage !== 'undefined' ? localStorage : null
  } catch {
    return null
  }
}

export function loadMapConfig(storage: Storage | null = getDefaultStorage()): MapConfig {
  if (!storage) return { ...DEFAULT_MAP_CONFIG }
  try {
    const raw = storage.getItem(MAP_CONFIG_STORAGE_KEY)
    if (!raw) return { ...DEFAULT_MAP_CONFIG }
    return sanitizeMapConfig(JSON.parse(raw))
  } catch {
    return { ...DEFAULT_MAP_CONFIG }
  }
}

export function saveMapConfig(
  config: MapConfig,
  storage: Storage | null = getDefaultStorage(),
): MapConfig {
  const sanitized = sanitizeMapConfig(config)
  if (storage) {
    try {
      storage.setItem(MAP_CONFIG_STORAGE_KEY, JSON.stringify(sanitized))
    } catch {
      // Ignore quota / private-mode storage errors
    }
  }
  return sanitized
}
