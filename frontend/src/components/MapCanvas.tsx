import * as maplibregl from 'maplibre-gl'
import type {
  GeoJSONSource,
  MapGeoJSONFeature,
  MapMouseEvent,
  StyleSpecification,
} from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { useEffect, useRef, useState } from 'react'

maplibregl.setWorkerUrl(maplibreWorkerUrl)
import type { SummitMapItem } from '../api/types.ts'
import {
  buildMapLibreStyle,
  SUMMIT_STATUS_COLORS,
  type ResolvedBasemap,
} from '../domain/map-config.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './MapCanvas.module.css'

export interface DraftCoords {
  lat: number
  lon: number
}

export interface MapCanvasProps {
  items: SummitMapItem[]
  selectedSummitId?: number
  basemap: ResolvedBasemap
  reloadToken?: number
  pickMode?: boolean
  draftCoords?: DraftCoords | null
  onSelectSummit?: (id: number) => void
  onPickCoords?: (coords: DraftCoords) => void
  onTileError?: () => void
  onTileRecovered?: () => void
  fitKey?: string
  height?: string
}

const SOURCE_ID = 'summits'
const LAYER_CLUSTERS = 'summit-clusters'
const LAYER_CLUSTER_COUNT = 'summit-cluster-count'
const LAYER_HALO = 'summit-selected-halo'
const LAYER_POINTS = 'summit-points'

const DEFAULT_CENTER: [number, number] = [14.22, 50.91]
const DEFAULT_ZOOM = 5

function supportsWebGL(): boolean {
  if (typeof document === 'undefined') return false
  try {
    const canvas = document.createElement('canvas')
    return Boolean(
      canvas.getContext('webgl2') ||
        canvas.getContext('webgl') ||
        canvas.getContext('experimental-webgl'),
    )
  } catch {
    return false
  }
}

function roundCoord(value: number): number {
  const rounded = Number(value.toFixed(6))
  return Object.is(rounded, -0) ? 0 : rounded
}

function toGeoJson(items: SummitMapItem[]) {
  return {
    type: 'FeatureCollection' as const,
    features: items.map((item) => ({
      type: 'Feature' as const,
      id: item.ID,
      geometry: {
        type: 'Point' as const,
        coordinates: [item.GPS_L, item.GPS_B] as [number, number],
      },
      properties: {
        id: item.ID,
        name: item.GIPFEL,
        area: item.GEBIET ?? '',
        status: item.STATUS,
        routes: item.N_WEGE,
        ascents: item.N_BEGEHUNGEN,
      },
    })),
  }
}

function addSummitLayers(
  map: maplibregl.Map,
  items: SummitMapItem[],
  selectedSummitId: number | undefined,
) {
  if (!map.getSource(SOURCE_ID)) {
    map.addSource(SOURCE_ID, {
      type: 'geojson',
      data: toGeoJson(items),
      cluster: true,
      clusterMaxZoom: 13,
      clusterRadius: 42,
    })
  }

  if (!map.getLayer(LAYER_CLUSTERS)) {
    map.addLayer({
      id: LAYER_CLUSTERS,
      type: 'circle',
      source: SOURCE_ID,
      filter: ['has', 'point_count'],
      paint: {
        'circle-color': [
          'step',
          ['get', 'point_count'],
          '#0f3460',
          15,
          '#1f4e8c',
          60,
          '#e94560',
        ],
        'circle-radius': ['step', ['get', 'point_count'], 15, 15, 19, 60, 24],
        'circle-stroke-width': 2,
        'circle-stroke-color': '#ffffff',
      },
    })
  }

  // Only add symbol text layer when the loaded style provides font glyphs (vector styles).
  const style = map.getStyle()
  if (style?.glyphs && !map.getLayer(LAYER_CLUSTER_COUNT)) {
    map.addLayer({
      id: LAYER_CLUSTER_COUNT,
      type: 'symbol',
      source: SOURCE_ID,
      filter: ['has', 'point_count'],
      layout: {
        'text-field': ['get', 'point_count_abbreviated'],
        'text-size': 12,
      },
      paint: {
        'text-color': '#ffffff',
      },
    })
  }

  if (!map.getLayer(LAYER_HALO)) {
    map.addLayer({
      id: LAYER_HALO,
      type: 'circle',
      source: SOURCE_ID,
      filter: ['all', ['!', ['has', 'point_count']], ['==', ['get', 'id'], selectedSummitId ?? -1]],
      paint: {
        'circle-radius': 13,
        'circle-color': 'rgba(245, 166, 35, 0.35)',
        'circle-stroke-width': 2.5,
        'circle-stroke-color': '#f5a623',
      },
    })
  }

  if (!map.getLayer(LAYER_POINTS)) {
    map.addLayer({
      id: LAYER_POINTS,
      type: 'circle',
      source: SOURCE_ID,
      filter: ['!', ['has', 'point_count']],
      paint: {
        'circle-radius': [
          'case',
          ['==', ['get', 'id'], selectedSummitId ?? -1],
          8.5,
          6.5,
        ],
        'circle-color': [
          'match',
          ['get', 'status'],
          'led',
          SUMMIT_STATUS_COLORS.led,
          'follow',
          SUMMIT_STATUS_COLORS.follow,
          'attempt',
          SUMMIT_STATUS_COLORS.attempt,
          'climbed',
          SUMMIT_STATUS_COLORS.climbed,
          SUMMIT_STATUS_COLORS.unclimbed,
        ],
        'circle-stroke-width': 2,
        'circle-stroke-color': '#ffffff',
      },
    })
  }
}

export default function MapCanvas({
  items,
  selectedSummitId,
  basemap,
  reloadToken = 0,
  pickMode = false,
  draftCoords = null,
  onSelectSummit,
  onPickCoords,
  onTileError,
  onTileRecovered,
  fitKey = '',
  height,
}: MapCanvasProps) {
  const { t } = useI18n()
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const draftMarkerRef = useRef<maplibregl.Marker | null>(null)
  const attrControlRef = useRef<maplibregl.AttributionControl | null>(null)
  const popupRef = useRef<maplibregl.Popup | null>(null)
  const [webglFailed, setWebglFailed] = useState(() => !supportsWebGL())

  const styleKey =
    basemap.kind === 'vector'
      ? `v:${basemap.styleUrl}:${reloadToken}`
      : `r:${basemap.preset}:${basemap.tileUrl}:${basemap.attribution}:${reloadToken}`

  const latestRef = useRef({
    items,
    selectedSummitId,
    basemap,
    styleKey,
    pickMode,
    onSelectSummit,
    onPickCoords,
    onTileError,
    onTileRecovered,
  })
  useEffect(() => {
    latestRef.current = {
      items,
      selectedSummitId,
      basemap,
      styleKey,
      pickMode,
      onSelectSummit,
      onPickCoords,
      onTileError,
      onTileRecovered,
    }
  })

  const appliedStyleKeyRef = useRef<string>('')
  const lastFitKeyRef = useRef<string>('')

  // Initialize MapLibre instance once
  useEffect(() => {
    if (webglFailed) return
    const el = containerRef.current
    if (!el) return

    const initial = latestRef.current
    let map: maplibregl.Map
    try {
      map = new maplibregl.Map({
        container: el,
        style: buildMapLibreStyle(initial.basemap) as string | StyleSpecification,
        center: DEFAULT_CENTER,
        zoom: DEFAULT_ZOOM,
        attributionControl: false,
      })
    } catch {
      queueMicrotask(() => setWebglFailed(true))
      return
    }

    appliedStyleKeyRef.current = initial.styleKey
    mapRef.current = map

    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    const attrCtrl = new maplibregl.AttributionControl({
      compact: false,
      customAttribution: initial.basemap.attribution,
    })
    attrControlRef.current = attrCtrl
    map.addControl(attrCtrl, 'bottom-right')

    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12 })
    popupRef.current = popup

    const setupLayers = () => {
      addSummitLayers(map, latestRef.current.items, latestRef.current.selectedSummitId)
      latestRef.current.onTileRecovered?.()
    }

    map.on('style.load', setupLayers)

    map.on('error', () => {
      // Never log raw event/URL details because user tile URLs may include API keys.
      latestRef.current.onTileError?.()
    })

    map.on('click', (event: MapMouseEvent) => {
      if (latestRef.current.pickMode) {
        latestRef.current.onPickCoords?.({
          lat: roundCoord(event.lngLat.lat),
          lon: roundCoord(event.lngLat.lng),
        })
        return
      }

      const pointLayers = [LAYER_POINTS, LAYER_CLUSTERS].filter((id) => map.getLayer(id))
      if (pointLayers.length === 0) return

      const features = map.queryRenderedFeatures(event.point, { layers: pointLayers }) as MapGeoJSONFeature[]
      const top = features[0]
      if (!top) return

      if (top.layer.id === LAYER_CLUSTERS) {
        const clusterId = Number(top.properties?.cluster_id)
        const source = map.getSource(SOURCE_ID) as GeoJSONSource | undefined
        if (source && Number.isFinite(clusterId) && top.geometry.type === 'Point') {
          const [lng, lat] = top.geometry.coordinates as [number, number]
          void source.getClusterExpansionZoom(clusterId).then((zoom) => {
            map.easeTo({ center: [lng, lat], zoom: Math.min(zoom + 0.5, 16), duration: 250 })
          })
        }
        return
      }

      const summitId = Number(top.properties?.id)
      if (Number.isInteger(summitId) && summitId > 0) {
        latestRef.current.onSelectSummit?.(summitId)
      }
    })

    map.on('mousemove', (event: MapMouseEvent) => {
      if (latestRef.current.pickMode) {
        popup.remove()
        return
      }
      const hoverLayers = [LAYER_POINTS, LAYER_CLUSTERS].filter((id) => map.getLayer(id))
      if (hoverLayers.length === 0) return
      const features = map.queryRenderedFeatures(event.point, { layers: hoverLayers })
      const top = features[0]
      if (!top) {
        map.getCanvas().style.cursor = ''
        popup.remove()
        return
      }
      map.getCanvas().style.cursor = 'pointer'
      if (top.layer.id === LAYER_POINTS && top.geometry.type === 'Point') {
        const [lng, lat] = top.geometry.coordinates as [number, number]
        const name = String(top.properties?.name ?? '')
        const area = String(top.properties?.area ?? '')
        const routes = Number(top.properties?.routes ?? 0)
        const ascents = Number(top.properties?.ascents ?? 0)
        const wrap = document.createElement('div')
        wrap.className = styles.popupContent ?? ''
        const title = document.createElement('strong')
        title.textContent = name
        wrap.appendChild(title)
        if (area) {
          const meta = document.createElement('div')
          meta.className = styles.popupMeta ?? ''
          meta.textContent = `${area} · ${routes} / ${ascents}`
          wrap.appendChild(meta)
        }
        popup.setLngLat([lng, lat]).setDOMContent(wrap).addTo(map)
      } else {
        popup.remove()
      }
    })

    const ro =
      typeof ResizeObserver !== 'undefined'
        ? new ResizeObserver(() => {
            map.resize()
          })
        : null
    ro?.observe(el)

    return () => {
      ro?.disconnect()
      draftMarkerRef.current?.remove()
      draftMarkerRef.current = null
      popup.remove()
      popupRef.current = null
      map.remove()
      mapRef.current = null
    }
  }, [webglFailed])

  // Switch basemap style or force retry when basemap/reloadToken changes
  useEffect(() => {
    const map = mapRef.current
    if (!map || appliedStyleKeyRef.current === styleKey) return
    appliedStyleKeyRef.current = styleKey

    if (attrControlRef.current) {
      map.removeControl(attrControlRef.current)
    }
    const nextAttr = new maplibregl.AttributionControl({
      compact: false,
      customAttribution: basemap.attribution,
    })
    attrControlRef.current = nextAttr
    map.addControl(nextAttr, 'bottom-right')

    map.setStyle(buildMapLibreStyle(basemap) as string | StyleSpecification)
  }, [basemap, styleKey])

  // Update GeoJSON data and selected marker highlighting
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    const source = map.getSource(SOURCE_ID) as GeoJSONSource | undefined
    if (source) {
      source.setData(toGeoJson(items))
    }
    if (map.getLayer(LAYER_HALO)) {
      map.setFilter(LAYER_HALO, [
        'all',
        ['!', ['has', 'point_count']],
        ['==', ['get', 'id'], selectedSummitId ?? -1],
      ])
    }
    if (map.getLayer(LAYER_POINTS)) {
      map.setPaintProperty(LAYER_POINTS, 'circle-radius', [
        'case',
        ['==', ['get', 'id'], selectedSummitId ?? -1],
        8.5,
        6.5,
      ])
    }
  }, [items, selectedSummitId])

  // Auto-fit viewport when geographic scope or initial dataset changes
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    const effectiveFitKey = `${fitKey}|${items.length}|${items[0]?.ID ?? ''}|${items[items.length - 1]?.ID ?? ''}`
    if (lastFitKeyRef.current === effectiveFitKey) return
    lastFitKeyRef.current = effectiveFitKey

    if (items.length === 0) {
      if (draftCoords) {
        map.jumpTo({ center: [draftCoords.lon, draftCoords.lat], zoom: 14 })
      }
      return
    }

    if (items.length === 1) {
      const only = items[0]!
      map.easeTo({ center: [only.GPS_L, only.GPS_B], zoom: 14, duration: 250 })
      return
    }

    const bounds = new maplibregl.LngLatBounds()
    for (const item of items) {
      bounds.extend([item.GPS_L, item.GPS_B])
    }
    map.fitBounds(bounds, { padding: 48, maxZoom: 15, duration: 300 })
  }, [items, fitKey, draftCoords])

  // Center on newly selected summit if it is outside the current viewport
  useEffect(() => {
    const map = mapRef.current
    if (!map || selectedSummitId == null) return
    const target = items.find((i) => i.ID === selectedSummitId)
    if (!target) return
    const bounds = map.getBounds()
    if (!bounds.contains([target.GPS_L, target.GPS_B])) {
      map.easeTo({
        center: [target.GPS_L, target.GPS_B],
        zoom: Math.max(map.getZoom(), 13),
        duration: 300,
      })
    }
  }, [selectedSummitId, items])

  // Render or update draggable draft pin for coordinate picking
  useEffect(() => {
    const map = mapRef.current
    if (!map) return

    if (!draftCoords) {
      draftMarkerRef.current?.remove()
      draftMarkerRef.current = null
      return
    }

    if (!draftMarkerRef.current) {
      const marker = new maplibregl.Marker({
        color: '#f5a623',
        draggable: pickMode,
      })
        .setLngLat([draftCoords.lon, draftCoords.lat])
        .addTo(map)
      marker.on('dragend', () => {
        const lngLat = marker.getLngLat()
        latestRef.current.onPickCoords?.({
          lat: roundCoord(lngLat.lat),
          lon: roundCoord(lngLat.lng),
        })
      })
      draftMarkerRef.current = marker
    } else {
      draftMarkerRef.current.setDraggable(pickMode)
      draftMarkerRef.current.setLngLat([draftCoords.lon, draftCoords.lat])
    }
  }, [draftCoords, pickMode])

  if (webglFailed) {
    return (
      <output className={styles.fallback}>
        {t('map.webglUnavailable')}
      </output>
    )
  }

  return (
    <section
      className={pickMode ? `${styles.wrapper} ${styles.pickMode}` : styles.wrapper}
      style={height ? { height, minHeight: height } : undefined}
      aria-label={t('map.regionLabel')}
    >
      <div ref={containerRef} className={styles.canvas} />
    </section>
  )
}
