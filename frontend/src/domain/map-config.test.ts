import { describe, expect, it } from 'vitest'
import {
  buildMapLibreStyle,
  DEFAULT_MAP_CONFIG,
  isPresetAvailable,
  loadMapConfig,
  MAP_CONFIG_STORAGE_KEY,
  redactTileUrl,
  resolveActiveBasemap,
  saveMapConfig,
  validateCustomTileUrl,
  type MapConfig,
  type ResolvedRasterBasemap,
  type ResolvedVectorBasemap,
} from './map-config.ts'

function createMemoryStorage(): Storage {
  const map = new Map<string, string>()
  return {
    get length() {
      return map.size
    },
    clear: () => map.clear(),
    getItem: (key: string) => map.get(key) ?? null,
    key: (index: number) => Array.from(map.keys())[index] ?? null,
    removeItem: (key: string) => {
      map.delete(key)
    },
    setItem: (key: string, value: string) => {
      map.set(key, value)
    },
  }
}

describe('validateCustomTileUrl', () => {
  it('accepts https XYZ templates and local http tile servers', () => {
    expect(validateCustomTileUrl('https://tiles.example.org/{z}/{x}/{y}.png')).toBeNull()
    expect(validateCustomTileUrl('https://tile.example.org/v1/{z}/{x}/{y}.webp?theme=topo')).toBeNull()
    expect(validateCustomTileUrl('http://localhost:8080/tiles/{z}/{x}/{y}.png')).toBeNull()
    expect(validateCustomTileUrl('http://127.0.0.1:9000/{z}/{x}/{y}.png')).toBeNull()
  })

  it('rejects empty, unsafe schemes, remote http, malformed URLs, and missing placeholders', () => {
    expect(validateCustomTileUrl('')).toBe('empty')
    expect(validateCustomTileUrl('   ')).toBe('empty')
    expect(validateCustomTileUrl('javascript:alert(1)/{z}/{x}/{y}')).toBe('unsafe_scheme')
    expect(validateCustomTileUrl('data:text/plain,{z}/{x}/{y}')).toBe('unsafe_scheme')
    expect(validateCustomTileUrl('file:///tiles/{z}/{x}/{y}.png')).toBe('unsafe_scheme')
    expect(validateCustomTileUrl('http://tiles.example.org/{z}/{x}/{y}.png')).toBe('unsafe_scheme')
    expect(validateCustomTileUrl('https://tiles.example.org/{z}/{x}.png')).toBe('missing_placeholders')
    expect(validateCustomTileUrl('https://tiles.example.org/static.png')).toBe('missing_placeholders')
    expect(validateCustomTileUrl('https://[invalid/{z}/{x}/{y}.png')).toBe('invalid_url')
  })
})

describe('resolveActiveBasemap and buildMapLibreStyle', () => {
  it('defaults to zero-config OpenFreeMap liberty vector tiles', () => {
    const basemap = resolveActiveBasemap(DEFAULT_MAP_CONFIG) as ResolvedVectorBasemap
    expect(basemap.kind).toBe('vector')
    expect(basemap.preset).toBe('openfreemap')
    expect(basemap.styleUrl).toBe('https://tiles.openfreemap.org/styles/liberty')
    expect(buildMapLibreStyle(basemap)).toBe('https://tiles.openfreemap.org/styles/liberty')
  })

  it('resolves BKG TopPlusOpen zero-key raster basemap with required attribution', () => {
    const basemap = resolveActiveBasemap({ ...DEFAULT_MAP_CONFIG, preset: 'topplusopen' })
    expect(basemap.kind).toBe('raster')
    expect(basemap.attribution).toContain('Bundesamt für Kartographie und Geodäsie')
    const style = buildMapLibreStyle(basemap) as Exclude<ReturnType<typeof buildMapLibreStyle>, string>
    expect(typeof style).toBe('object')
    expect(style.sources['raster-basemap']?.tiles[0]).toContain('{z}/{y}/{x}.png')
  })

  it('requires an API key for Mapy.com outdoor and encodes it safely', () => {
    expect(isPresetAvailable('mapy-outdoor', DEFAULT_MAP_CONFIG)).toBe(false)
    expect(resolveActiveBasemap({ ...DEFAULT_MAP_CONFIG, preset: 'mapy-outdoor' }).preset).toBe(
      'openfreemap',
    )

    const withKey: MapConfig = {
      ...DEFAULT_MAP_CONFIG,
      preset: 'mapy-outdoor',
      mapyApiKey: 'secret-key+123',
      mapyRetina: true,
    }
    expect(isPresetAvailable('mapy-outdoor', withKey)).toBe(true)
    const basemap = resolveActiveBasemap(withKey) as ResolvedRasterBasemap
    expect(basemap.kind).toBe('raster')
    expect(basemap.tileUrl).toBe(
      'https://api.mapy.com/v1/maptiles/outdoor/256@2x/{z}/{x}/{y}?apikey=secret-key%2B123',
    )
    expect(redactTileUrl(basemap.tileUrl)).not.toContain('secret-key')
    expect(redactTileUrl(basemap.tileUrl)).toContain('apikey=***')
  })

  it('resolves valid custom XYZ and falls back to OpenFreeMap for invalid URLs', () => {
    const invalid: MapConfig = {
      ...DEFAULT_MAP_CONFIG,
      preset: 'custom-xyz',
      customUrl: 'javascript:alert(1)',
    }
    expect(isPresetAvailable('custom-xyz', invalid)).toBe(false)
    expect(resolveActiveBasemap(invalid).preset).toBe('openfreemap')

    const valid: MapConfig = {
      ...DEFAULT_MAP_CONFIG,
      preset: 'custom-xyz',
      customUrl: 'https://topo.example.org/{z}/{x}/{y}.png',
      customAttribution: '© Example Topo',
    }
    const basemap = resolveActiveBasemap(valid)
    expect(basemap.preset).toBe('custom-xyz')
    expect(basemap.attribution).toBe('© Example Topo')
  })
})

describe('localStorage persistence', () => {
  it('round-trips settings under tb.map.config and falls back cleanly on corrupt JSON', () => {
    const storage = createMemoryStorage()
    expect(loadMapConfig(storage)).toEqual(DEFAULT_MAP_CONFIG)

    const saved = saveMapConfig(
      {
        preset: 'mapy-outdoor',
        openFreeMapStyle: 'bright',
        mapyApiKey: 'my-secret-token',
        mapyRetina: false,
        customUrl: 'https://tiles.example.org/{z}/{x}/{y}.png',
        customAttribution: '© Custom',
      },
      storage,
    )
    expect(storage.getItem(MAP_CONFIG_STORAGE_KEY)).toBeTruthy()
    expect(loadMapConfig(storage)).toEqual(saved)

    storage.setItem(MAP_CONFIG_STORAGE_KEY, '{not-json')
    expect(loadMapConfig(storage)).toEqual(DEFAULT_MAP_CONFIG)
  })
})
