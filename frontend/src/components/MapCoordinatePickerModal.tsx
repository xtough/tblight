import { lazy, Suspense, useState } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import { useGipfelMap } from '../api/queries.ts'
import { formatWgs84 } from '../domain/coordinates.ts'
import {
  isPresetAvailable,
  loadMapConfig,
  resolveActiveBasemap,
  saveMapConfig,
  type BasemapPreset,
  type MapConfig,
} from '../domain/map-config.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import editStyles from './EditControls.module.css'
import type { DraftCoords } from './MapCanvas.tsx'
import styles from './MapCoordinatePickerModal.module.css'

const MapCanvas = lazy(() => import('./MapCanvas.tsx'))

export interface MapCoordinatePickerModalProps {
  isOpen: boolean
  initialCoords: DraftCoords | null
  gebietId?: number | null
  regionId?: number | null
  onCancel: () => void
  onConfirm: (coords: DraftCoords) => void
}

export default function MapCoordinatePickerModal({
  isOpen,
  initialCoords,
  gebietId,
  regionId,
  onCancel,
  onConfirm,
}: MapCoordinatePickerModalProps) {
  const { t } = useI18n()
  const [picked, setPicked] = useState<DraftCoords | null>(initialCoords)
  const [config, setConfig] = useState<MapConfig>(() => loadMapConfig())
  const [tileError, setTileError] = useState(false)
  const [reloadToken, setReloadToken] = useState(0)

  const needSiblings = isOpen && initialCoords == null
  const areaQuery = useGipfelMap(
    { gebiet_id: gebietId ?? undefined },
    needSiblings && gebietId != null && gebietId > 0,
  )
  const needRegionFallback =
    needSiblings &&
    regionId != null &&
    regionId > 0 &&
    (gebietId == null || gebietId <= 0 || areaQuery.data?.positioned === 0)
  const regionQuery = useGipfelMap({ region_id: regionId ?? undefined }, needRegionFallback)

  const siblingItems =
    initialCoords != null
      ? []
      : (areaQuery.data?.items.length ? areaQuery.data.items : (regionQuery.data?.items ?? []))

  const basemap = resolveActiveBasemap(config)
  const fitKey = initialCoords
    ? `init:${initialCoords.lat},${initialCoords.lon}`
    : `sib:${gebietId ?? ''}:${regionId ?? ''}:${siblingItems.length}`

  const handlePresetChange = (preset: BasemapPreset) => {
    setConfig(saveMapConfig({ ...config, preset }))
    setTileError(false)
  }

  return (
    <ModalOverlay
      className={editStyles.overlay}
      isOpen={isOpen}
      isDismissable
      onOpenChange={(open) => {
        if (!open) onCancel()
      }}
    >
      <Modal>
        <Dialog className={styles.dialog}>
          <Heading slot="title">{t('map.pickerModalTitle')}</Heading>
          <p className={styles.hint}>{t('map.pickerModalHint')}</p>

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

            <output className={styles.preview}>
              {picked ? formatWgs84(picked.lat, picked.lon) : t('map.pickerNoSelection')}
            </output>
          </div>

          {tileError ? (
            <div className={styles.notice} role="alert">
              <span>{t('map.tileErrorNotice')}</span>
              <Button
                type="button"
                className={editStyles.button}
                onPress={() => {
                  setTileError(false)
                  setReloadToken((n) => n + 1)
                }}
              >
                {t('map.retryTiles')}
              </Button>
            </div>
          ) : null}

          <Suspense fallback={<div className={styles.loadingBox}>{t('map.loading')}</div>}>
            <MapCanvas
              items={siblingItems}
              basemap={basemap}
              reloadToken={reloadToken}
              pickMode
              draftCoords={picked}
              onPickCoords={setPicked}
              onTileError={() => setTileError(true)}
              onTileRecovered={() => setTileError(false)}
              fitKey={fitKey}
              height="380px"
            />
          </Suspense>

          <div className={editStyles.actions}>
            <Button
              type="button"
              className={`${editStyles.button} ${editStyles.primary}`}
              isDisabled={!picked}
              onPress={() => {
                if (picked) onConfirm(picked)
              }}
            >
              {t('map.pickerConfirm')}
            </Button>
            <Button type="button" className={editStyles.button} onPress={onCancel}>
              {t('edit.cancel')}
            </Button>
          </div>
        </Dialog>
      </Modal>
    </ModalOverlay>
  )
}
