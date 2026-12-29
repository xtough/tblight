import { useState, type FormEvent } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import {
  DEFAULT_MAP_CONFIG,
  OPENFREEMAP_STYLES,
  validateCustomTileUrl,
  type BasemapPreset,
  type CustomTileUrlError,
  type MapConfig,
  type OpenFreeMapStyle,
} from '../domain/map-config.ts'
import type { MessageKey } from '../i18n/de.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import editStyles from './EditControls.module.css'
import styles from './MapSettingsDialog.module.css'

const CUSTOM_URL_ERROR_KEY: Record<CustomTileUrlError, MessageKey> = {
  empty: 'map.customUrlErrorEmpty',
  unsafe_scheme: 'map.customUrlErrorScheme',
  invalid_url: 'map.customUrlErrorInvalid',
  missing_placeholders: 'map.customUrlErrorPlaceholders',
}

const OFM_STYLE_KEY: Record<OpenFreeMapStyle, MessageKey> = {
  liberty: 'map.ofmStyleLiberty',
  bright: 'map.ofmStyleBright',
  positron: 'map.ofmStylePositron',
  fiord: 'map.ofmStyleFiord',
}

interface Props {
  isOpen: boolean
  config: MapConfig
  onClose: () => void
  onSave: (next: MapConfig) => void
}

export function MapSettingsDialog({ isOpen, config, onClose, onSave }: Props) {
  const { t } = useI18n()
  const [draft, setDraft] = useState<MapConfig>(config)
  const [showKey, setShowKey] = useState(false)
  const [errorKey, setErrorKey] = useState<MessageKey | null>(null)

  const handleOpenChange = (open: boolean) => {
    if (!open) {
      setShowKey(false)
      setErrorKey(null)
      onClose()
    }
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    setErrorKey(null)

    if (draft.preset === 'mapy-outdoor' && !draft.mapyApiKey.trim()) {
      setErrorKey('map.mapyKeyRequired')
      return
    }

    const trimmedCustom = draft.customUrl.trim()
    if (draft.preset === 'custom-xyz' || trimmedCustom.length > 0) {
      const urlErr = validateCustomTileUrl(trimmedCustom)
      if (urlErr) {
        setErrorKey(CUSTOM_URL_ERROR_KEY[urlErr])
        return
      }
    }

    onSave({
      ...draft,
      mapyApiKey: draft.mapyApiKey.trim(),
      customUrl: trimmedCustom,
      customAttribution: draft.customAttribution.trim(),
    })
    setShowKey(false)
    onClose()
  }

  const handleReset = () => {
    setDraft({ ...DEFAULT_MAP_CONFIG })
    setErrorKey(null)
  }

  return (
    <ModalOverlay
      className={editStyles.overlay}
      isOpen={isOpen}
      isDismissable
      onOpenChange={handleOpenChange}
    >
      <Modal>
        <Dialog className={editStyles.dialog}>
          <Heading slot="title">{t('map.settingsTitle')}</Heading>
          <form className={editStyles.form} onSubmit={handleSubmit}>
            <p className={styles.localNote}>{t('map.settingsLocalNote')}</p>

            <label className={editStyles.field}>
              {t('map.basemapLabel')}
              <select
                value={draft.preset}
                onChange={(e) => {
                  setErrorKey(null)
                  setDraft((prev) => ({ ...prev, preset: e.target.value as BasemapPreset }))
                }}
              >
                <option value="openfreemap">{t('map.presetOpenFreeMap')}</option>
                <option value="topplusopen">{t('map.presetTopPlusOpen')}</option>
                <option value="mapy-outdoor">{t('map.presetMapyOutdoor')}</option>
                <option value="custom-xyz">{t('map.presetCustomXyz')}</option>
              </select>
            </label>

            <label className={editStyles.field}>
              {t('map.ofmStyleLabel')}
              <select
                value={draft.openFreeMapStyle}
                onChange={(e) =>
                  setDraft((prev) => ({
                    ...prev,
                    openFreeMapStyle: e.target.value as OpenFreeMapStyle,
                  }))
                }
              >
                {OPENFREEMAP_STYLES.map((style) => (
                  <option key={style} value={style}>
                    {t(OFM_STYLE_KEY[style])}
                  </option>
                ))}
              </select>
            </label>

            <div className={editStyles.field}>
              <label htmlFor="mapy-api-key">{t('map.mapyApiKeyLabel')}</label>
              <div className={styles.keyRow}>
                <input
                  id="mapy-api-key"
                  type={showKey ? 'text' : 'password'}
                  autoComplete="off"
                  spellCheck={false}
                  value={draft.mapyApiKey}
                  onChange={(e) => {
                    setErrorKey(null)
                    setDraft((prev) => ({ ...prev, mapyApiKey: e.target.value }))
                  }}
                />
                <Button
                  type="button"
                  className={editStyles.button}
                  onPress={() => setShowKey((prev) => !prev)}
                >
                  {t(showKey ? 'map.hideKey' : 'map.showKey')}
                </Button>
              </div>
              <p className={styles.hint}>{t('map.mapyApiKeyHint')}</p>
            </div>

            <label className={styles.checkbox}>
              <input
                type="checkbox"
                checked={draft.mapyRetina}
                onChange={(e) => setDraft((prev) => ({ ...prev, mapyRetina: e.target.checked }))}
              />
              {t('map.mapyRetinaLabel')}
            </label>

            <label className={editStyles.field}>
              {t('map.customUrlLabel')}
              <input
                type="text"
                placeholder={t('map.customUrlPlaceholder')}
                value={draft.customUrl}
                onChange={(e) => {
                  setErrorKey(null)
                  setDraft((prev) => ({ ...prev, customUrl: e.target.value }))
                }}
              />
            </label>

            <label className={editStyles.field}>
              {t('map.customAttributionLabel')}
              <input
                type="text"
                placeholder={t('map.customAttributionPlaceholder')}
                value={draft.customAttribution}
                onChange={(e) =>
                  setDraft((prev) => ({ ...prev, customAttribution: e.target.value }))
                }
              />
            </label>

            {errorKey ? (
              <p className={editStyles.error} role="alert">
                {t(errorKey)}
              </p>
            ) : null}

            <div className={editStyles.actions}>
              <Button type="submit" className={`${editStyles.button} ${editStyles.primary}`}>
                {t('map.saveSettings')}
              </Button>
              <Button type="button" className={editStyles.button} onPress={handleReset}>
                {t('map.resetDefaults')}
              </Button>
              <Button type="button" className={editStyles.button} onPress={onClose}>
                {t('edit.cancel')}
              </Button>
            </div>
          </form>
        </Dialog>
      </Modal>
    </ModalOverlay>
  )
}
