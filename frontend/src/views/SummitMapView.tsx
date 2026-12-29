import { lazy, Suspense, useState } from 'react'
import { Button } from 'react-aria-components'
import { useGipfelMap } from '../api/queries.ts'
import type { GipfelMapParams, SummitMapStatus } from '../api/types.ts'
import editStyles from '../components/EditControls.module.css'
import type { DraftCoords } from '../components/MapCanvas.tsx'
import { MapSettingsDialog } from '../components/MapSettingsDialog.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatCount } from '../domain/format.ts'
import {
  isPresetAvailable,
  loadMapConfig,
  resolveActiveBasemap,
  saveMapConfig,
  SUMMIT_STATUS_COLORS,
  type BasemapPreset,
  type MapConfig,
} from '../domain/map-config.ts'
import type { MessageKey } from '../i18n/de.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './SummitMapView.module.css'

const MapCanvas = lazy(() => import('../components/MapCanvas.tsx'))

export interface MapPickSession {
  active: boolean
  coords: DraftCoords | null
  onPicked: (coords: DraftCoords) => void
  onCancel: () => void
}

const OWNER_LEGEND: ReadonlyArray<{ status: SummitMapStatus; labelKey: MessageKey }> = [
  { status: 'led', labelKey: 'map.statusLed' },
  { status: 'follow', labelKey: 'map.statusFollow' },
  { status: 'attempt', labelKey: 'map.statusAttempt' },
  { status: 'unclimbed', labelKey: 'map.statusUnclimbed' },
]

const OWNERLESS_LEGEND: ReadonlyArray<{ status: SummitMapStatus; labelKey: MessageKey }> = [
  { status: 'climbed', labelKey: 'map.statusClimbed' },
  { status: 'unclimbed', labelKey: 'map.statusUnclimbed' },
]

interface Props {
  filters: GipfelMapParams
  hasOwner: boolean
  selectedSummitId?: number
  onSelectSummit: (id: number) => void
  pickSession?: MapPickSession | null
}

export default function SummitMapView({
  filters,
  hasOwner,
  selectedSummitId,
  onSelectSummit,
  pickSession,
}: Props) {
  const { t, locale } = useI18n()
  const mapQuery = useGipfelMap(filters)
  const [config, setConfig] = useState<MapConfig>(() => loadMapConfig())
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [unpositionedOpen, setUnpositionedOpen] = useState(false)
  const [tileError, setTileError] = useState(false)
  const [reloadToken, setReloadToken] = useState(0)

  const basemap = resolveActiveBasemap(config)
  const legendItems = hasOwner ? OWNER_LEGEND : OWNERLESS_LEGEND
  const fitKey = JSON.stringify(filters)

  const handlePresetChange = (preset: BasemapPreset) => {
    const next = saveMapConfig({ ...config, preset })
    setConfig(next)
    setTileError(false)
  }

  const handleSaveSettings = (next: MapConfig) => {
    const saved = saveMapConfig(next)
    setConfig(saved)
    setTileError(false)
  }

  const handleRetry = () => {
    setTileError(false)
    setReloadToken((n) => n + 1)
  }

  return (
    <div className={styles.root}>
      <QueryView query={mapQuery}>
        {(data) => (
          <>
            <div className={styles.toolbar}>
              <label className={styles.basemapControl}>
                {t('map.basemapLabel')}
                <select
                  aria-label={t('map.basemapLabel')}
                  value={basemap.preset}
                  onChange={(e) => handlePresetChange(e.target.value as BasemapPreset)}
                >
                  <option value="openfreemap">{t('map.presetOpenFreeMap')}</option>
                  <option value="topplusopen">{t('map.presetTopPlusOpen')}</option>
                  {isPresetAvailable('mapy-outdoor', config) ? (
                    <option value="mapy-outdoor">{t('map.presetMapyOutdoor')}</option>
                  ) : null}
                  {isPresetAvailable('custom-xyz', config) ? (
                    <option value="custom-xyz">{t('map.presetCustomXyz')}</option>
                  ) : null}
                </select>
              </label>

              <Button
                type="button"
                className={editStyles.button}
                onPress={() => setSettingsOpen(true)}
              >
                {t('map.settingsAction')}
              </Button>

              <div className={styles.coverageGroup}>
                <span className={styles.coverage}>
                  {t('map.coverage', {
                    positioned: formatCount(data.positioned, locale),
                    total: formatCount(data.total, locale),
                  })}
                </span>
                {data.unpositioned > 0 ? (
                  <Button
                    type="button"
                    className={editStyles.button}
                    aria-expanded={unpositionedOpen}
                    onPress={() => setUnpositionedOpen((prev) => !prev)}
                  >
                    {t('map.unpositionedButton', {
                      count: formatCount(data.unpositioned, locale),
                    })}
                  </Button>
                ) : null}
              </div>
            </div>

            {pickSession?.active ? (
              <output className={styles.pickBanner}>
                <span>{t('map.pickActiveNotice')}</span>
                <Button
                  type="button"
                  className={editStyles.button}
                  onPress={pickSession.onCancel}
                >
                  {t('map.pickCancel')}
                </Button>
              </output>
            ) : null}

            {tileError ? (
              <div className={styles.notice} role="alert">
                <span>{t('map.tileErrorNotice')}</span>
                <div className={editStyles.actions}>
                  <Button type="button" className={editStyles.button} onPress={handleRetry}>
                    {t('map.retryTiles')}
                  </Button>
                  <Button
                    type="button"
                    className={editStyles.button}
                    onPress={() => setSettingsOpen(true)}
                  >
                    {t('map.settingsAction')}
                  </Button>
                </div>
              </div>
            ) : null}

            {unpositionedOpen && data.unpositioned_items.length > 0 ? (
              <section
                className={styles.unpositionedPanel}
                aria-label={t('map.unpositionedTitle', { count: data.unpositioned })}
              >
                <div className={styles.unpositionedHeader}>
                  <h3>
                    {t('map.unpositionedTitle', {
                      count: formatCount(data.unpositioned, locale),
                    })}
                  </h3>
                  <Button
                    type="button"
                    className={editStyles.button}
                    onPress={() => setUnpositionedOpen(false)}
                  >
                    {t('panel.close')}
                  </Button>
                </div>
                <p className={styles.unpositionedHint}>{t('map.unpositionedHint')}</p>
                <ul className={styles.unpositionedList}>
                  {data.unpositioned_items.map((item) => (
                    <li key={item.ID}>
                      <Button
                        type="button"
                        className={styles.unpositionedItem}
                        onPress={() => {
                          onSelectSummit(item.ID)
                          setUnpositionedOpen(false)
                        }}
                      >
                        <span>
                          <span
                            className={styles.swatch}
                            style={{ backgroundColor: SUMMIT_STATUS_COLORS[item.STATUS] }}
                            aria-hidden="true"
                          />{' '}
                          {item.GIPFEL}
                        </span>
                        {item.GEBIET ? (
                          <span className={styles.unpositionedArea}>{item.GEBIET}</span>
                        ) : null}
                      </Button>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}

            {data.positioned === 0 && !pickSession?.active ? (
              <Empty>{t('map.noPositionedSummits')}</Empty>
            ) : null}

            <Suspense fallback={<div className={styles.loadingBox}>{t('map.loading')}</div>}>
              <MapCanvas
                items={data.items}
                selectedSummitId={selectedSummitId}
                basemap={basemap}
                reloadToken={reloadToken}
                pickMode={Boolean(pickSession?.active)}
                draftCoords={pickSession?.coords ?? null}
                onSelectSummit={onSelectSummit}
                onPickCoords={pickSession?.onPicked}
                onTileError={() => setTileError(true)}
                onTileRecovered={() => setTileError(false)}
                fitKey={fitKey}
              />
            </Suspense>

            <div className={styles.legend} aria-label={t('map.legendLabel')}>
              {legendItems.map(({ status, labelKey }) => (
                <span key={status} className={styles.legendItem}>
                  <span
                    className={styles.swatch}
                    style={{ backgroundColor: SUMMIT_STATUS_COLORS[status] }}
                    aria-hidden="true"
                  />
                  {t(labelKey)}
                </span>
              ))}
            </div>
          </>
        )}
      </QueryView>

      {settingsOpen ? (
        <MapSettingsDialog
          key={JSON.stringify(config)}
          isOpen={settingsOpen}
          config={config}
          onClose={() => setSettingsOpen(false)}
          onSave={handleSaveSettings}
        />
      ) : null}
    </div>
  )
}
