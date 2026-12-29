import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useId, useRef, useState } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import {
  applyCatalogImport,
  downloadBackup,
  previewCatalogImport,
  restoreBackup,
} from '../api/endpoints.ts'
import { useBackupStatus, useOwner } from '../api/queries.ts'
import type {
  BackupFormat,
  BackupRestoreResult,
  BackupStatus,
  CatalogEntityCounts,
  CatalogImportMode,
  CatalogImportPreview,
  CatalogImportResult,
} from '../api/types.ts'
import { describeError, QueryView } from '../components/StateViews.tsx'
import { formatBytes, formatCount, formatTimestamp, personName } from '../domain/format.ts'
import type { MessageKey } from '../i18n/de.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './DatenbankView.module.css'

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  try {
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.append(link)
    link.click()
    link.remove()
  } finally {
    URL.revokeObjectURL(url)
  }
}

function StatusCard({ status }: { status: BackupStatus }) {
  const { t, locale } = useI18n()
  const ownerQuery = useOwner()
  const owner = ownerQuery.data?.owner ?? null

  return (
    <section className={styles.card}>
      <h3>{t('db.statusHeading')}</h3>
      {!status.exists ? (
        <output className={styles.notice}>{t('db.missing')}</output>
      ) : (
        <>
          {status.writable_schema === false ? (
            <output className={styles.notice}>{t('db.unconstrained')}</output>
          ) : null}
          <dl className={styles.meta}>
            <dt>{t('db.file')}</dt>
            <dd>{status.filename}</dd>
            <dt>{t('db.size')}</dt>
            <dd>{formatBytes(status.size_bytes, locale)}</dd>
            <dt>{t('db.modified')}</dt>
            <dd>{formatTimestamp(status.modified_at, locale)}</dd>
            {status.tables !== null ? (
              <>
                <dt>{t('db.tables')}</dt>
                <dd>{formatCount(status.tables, locale)}</dd>
              </>
            ) : null}
            {status.counts !== null ? (
              <>
                <dt>{t('db.summary')}</dt>
                <dd>
                  {t('db.summaryCounts', {
                    gebiete: formatCount(status.counts.gebiete, locale),
                    gipfel: formatCount(status.counts.gipfel, locale),
                    wege: formatCount(status.counts.wege, locale),
                    begehungen: formatCount(status.counts.begehungen, locale),
                  })}
                </dd>
              </>
            ) : null}
            {ownerQuery.isSuccess ? (
              <>
                <dt>{t('db.owner')}</dt>
                <dd>
                  {owner ? (
                    personName(owner.VORNAME, owner.NAME) || owner.SPITZNAME || `#${owner.ID}`
                  ) : (
                    <>
                      {t('db.ownerUnset')}{' '}
                      <Link to="/personen" className={styles.inlineLink}>
                        {t('db.ownerSetupLink')}
                      </Link>
                    </>
                  )}
                </dd>
              </>
            ) : null}
          </dl>
        </>
      )}

      <hr className={styles.divider} />
      <div>
        <div className={styles.previousLabel}>{t('db.previousHeading')}</div>
        <div className={styles.previousValue}>
          {status.previous.exists
            ? t('db.previousAvailable', {
                filename: status.previous.filename,
                size: formatBytes(status.previous.size_bytes, locale),
                modified: formatTimestamp(status.previous.modified_at, locale),
              })
            : t('db.previousNone')}
        </div>
      </div>
    </section>
  )
}

const CATALOG_ENTITY_ROWS: ReadonlyArray<{
  key: keyof CatalogEntityCounts
  labelKey: MessageKey
}> = [
  { key: 'countries', labelKey: 'db.catalogEntityCountries' },
  { key: 'regions', labelKey: 'db.catalogEntityRegions' },
  { key: 'areas', labelKey: 'db.catalogEntityAreas' },
  { key: 'summit_groups', labelKey: 'db.catalogEntityGroups' },
  { key: 'summits', labelKey: 'db.catalogEntitySummits' },
  { key: 'routes', labelKey: 'db.catalogEntityRoutes' },
  { key: 'msl', labelKey: 'db.catalogEntityMsl' },
]

function CatalogImportCard({ canImport }: { canImport: boolean }) {
  const { t, locale } = useI18n()
  const queryClient = useQueryClient()
  const fileInputId = useId()
  const modeSelectId = useId()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [mode, setMode] = useState<CatalogImportMode>('fill-missing')
  const [preview, setPreview] = useState<CatalogImportPreview | null>(null)
  const [isPreviewing, setIsPreviewing] = useState(false)
  const [isApplying, setIsApplying] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [result, setResult] = useState<CatalogImportResult | null>(null)

  const busy = isPreviewing || isApplying

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null
    setSelectedFile(file)
    setPreview(null)
    setError(null)
    setResult(null)
  }

  const handleModeChange = (event: React.ChangeEvent<HTMLSelectElement>) => {
    setMode(event.target.value as CatalogImportMode)
    setPreview(null)
    setError(null)
    setResult(null)
  }

  const handlePreview = async () => {
    if (!selectedFile) return
    setIsPreviewing(true)
    setError(null)
    setResult(null)
    setPreview(null)
    try {
      const nextPreview = await previewCatalogImport(selectedFile, mode)
      setPreview(nextPreview)
    } catch (err) {
      setError(err)
    } finally {
      setIsPreviewing(false)
    }
  }

  const handleApply = async () => {
    if (!selectedFile || !preview) return
    setIsApplying(true)
    setError(null)
    try {
      const applied = await applyCatalogImport(selectedFile, mode)
      setResult(applied)
      setPreview(null)
      setSelectedFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      await queryClient.invalidateQueries()
    } catch (err) {
      setError(err)
    } finally {
      setIsApplying(false)
    }
  }

  const hasNewLookups =
    preview !== null &&
    (preview.new_lookups.countries > 0 ||
      preview.new_lookups.scales > 0 ||
      preview.new_lookups.rock_types > 0)

  return (
    <section className={styles.card}>
      <h3>{t('db.catalogHeading')}</h3>
      <p className={styles.description}>{t('db.catalogDescription')}</p>

      <div className={styles.fileRow}>
        <label className={styles.fileLabel} htmlFor={fileInputId}>
          {t('db.catalogChooseFile')}
        </label>
        <input
          ref={fileInputRef}
          id={fileInputId}
          className={styles.fileInput}
          type="file"
          accept=".json,.zip,.tblight.json,.tblight.zip"
          disabled={busy || !canImport}
          onChange={handleFileChange}
        />
        {selectedFile ? (
          <div className={styles.selectedInfo}>
            {t('db.selectedFile', {
              name: selectedFile.name,
              size: formatBytes(selectedFile.size, locale),
            })}
          </div>
        ) : null}
      </div>

      <div className={styles.modeRow}>
        <label className={styles.fileLabel} htmlFor={modeSelectId}>
          {t('db.catalogModeLabel')}
        </label>
        <select
          id={modeSelectId}
          className={styles.modeSelect}
          value={mode}
          disabled={busy || !canImport}
          onChange={handleModeChange}
        >
          <option value="fill-missing">{t('db.catalogModeFillMissing')}</option>
          <option value="add-only">{t('db.catalogModeAddOnly')}</option>
          <option value="update-metadata">{t('db.catalogModeUpdateMetadata')}</option>
        </select>
      </div>

      <div className={styles.actions}>
        <Button
          className={styles.secondaryBtn}
          isDisabled={!canImport || !selectedFile || busy}
          onPress={() => void handlePreview()}
        >
          {isPreviewing ? t('db.catalogPreviewing') : t('db.catalogPreviewAction')}
        </Button>
        <Button
          className={styles.primaryBtn}
          isDisabled={!canImport || !selectedFile || !preview || busy}
          onPress={() => void handleApply()}
        >
          {isApplying ? t('db.catalogApplying') : t('db.catalogApplyAction')}
        </Button>
      </div>

      {preview ? (
        <div className={styles.previewBox} aria-live="polite">
          <div className={styles.previewTitle}>{t('db.catalogPreviewHeading')}</div>
          <div className={styles.previewMeta}>
            {t('db.catalogMeta', {
              profile: preview.package.profile,
              format: preview.package.input_format,
              source: preview.package.source
                ? t('db.catalogMetaSource', { source: preview.package.source })
                : '',
            })}
          </div>
          <table className={styles.previewTable}>
            <thead>
              <tr>
                <th>{t('db.catalogColEntity')}</th>
                <th>{t('db.catalogColAdded')}</th>
                <th>{t('db.catalogColUpdated')}</th>
                <th>{t('db.catalogColSkipped')}</th>
              </tr>
            </thead>
            <tbody>
              {CATALOG_ENTITY_ROWS.map(({ key, labelKey }) => {
                const row = preview.entities[key]
                if (row.added === 0 && row.updated === 0 && row.skipped === 0) return null
                return (
                  <tr key={key}>
                    <td>{t(labelKey)}</td>
                    <td>{formatCount(row.added, locale)}</td>
                    <td>{formatCount(row.updated, locale)}</td>
                    <td>{formatCount(row.skipped, locale)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          {hasNewLookups ? (
            <div className={styles.notice}>
              {t('db.catalogNewLookups', {
                countries: formatCount(preview.new_lookups.countries, locale),
                scales: formatCount(preview.new_lookups.scales, locale),
                rockTypes: formatCount(preview.new_lookups.rock_types, locale),
              })}
            </div>
          ) : null}
          {preview.warnings.length > 0 ? (
            <div className={styles.notice}>
              <div>{t('db.catalogWarningsHeading', { count: preview.warnings.length })}</div>
              <ul className={styles.warningsList}>
                {preview.warnings.map((warning, idx) => (
                  <li key={`${idx}-${warning}`}>{warning}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}

      {error ? (
        <div className={styles.error} role="alert">
          {t('db.catalogFailed', { reason: describeError(error, t) })}
        </div>
      ) : null}

      {result ? (
        <output className={styles.success}>
          <p>
            {t('db.catalogSuccess', {
              regions: formatCount(result.entities.regions.added, locale),
              areas: formatCount(result.entities.areas.added, locale),
              summits: formatCount(result.entities.summits.added, locale),
              routes: formatCount(result.entities.routes.added, locale),
              updatedRoutes: formatCount(result.entities.routes.updated, locale),
            })}
          </p>
          {result.previous_backup_created && result.previous_backup_filename ? (
            <p>
              {t('db.catalogPreviousSaved', {
                filename: result.previous_backup_filename,
              })}
            </p>
          ) : null}
        </output>
      ) : null}
    </section>
  )
}

export function DatenbankView() {
  const { t, locale } = useI18n()
  const queryClient = useQueryClient()
  const statusQuery = useBackupStatus()
  const fileInputId = useId()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [downloadingFormat, setDownloadingFormat] = useState<BackupFormat | null>(null)
  const [downloadError, setDownloadError] = useState<unknown>(null)

  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [isRestoring, setIsRestoring] = useState(false)
  const [restoreError, setRestoreError] = useState<unknown>(null)
  const [restoreResult, setRestoreResult] = useState<BackupRestoreResult | null>(null)

  const handleDownload = async (format: BackupFormat) => {
    setDownloadError(null)
    setDownloadingFormat(format)
    try {
      const { blob, filename } = await downloadBackup(format)
      const fallback = format === 'zip' ? 'TB6-backup.sqlite.zip' : 'TB6-backup.sqlite'
      triggerBrowserDownload(blob, filename ?? fallback)
    } catch (error) {
      setDownloadError(error)
    } finally {
      setDownloadingFormat(null)
    }
  }

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null
    setSelectedFile(file)
    setRestoreError(null)
    setRestoreResult(null)
  }

  const handleConfirmRestore = async () => {
    if (!selectedFile) return
    setIsRestoring(true)
    setRestoreError(null)
    setRestoreResult(null)
    try {
      const result = await restoreBackup(selectedFile)
      setRestoreResult(result)
      setConfirmOpen(false)
      setSelectedFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      await queryClient.invalidateQueries()
    } catch (error) {
      setRestoreError(error)
      setConfirmOpen(false)
    } finally {
      setIsRestoring(false)
    }
  }

  const canDownload = Boolean(statusQuery.data?.exists) && downloadingFormat === null
  const canCatalogImport =
    Boolean(statusQuery.data?.exists) && statusQuery.data?.writable_schema !== false

  return (
    <div className={styles.page}>
      <h2 className={styles.heading}>{t('db.title')}</h2>

      <QueryView query={statusQuery}>{(status) => <StatusCard status={status} />}</QueryView>

      <section className={styles.card}>
        <h3>{t('db.backupHeading')}</h3>
        <p className={styles.description}>{t('db.backupDescription')}</p>
        <div className={styles.actions}>
          <Button
            className={styles.primaryBtn}
            isDisabled={!canDownload}
            onPress={() => void handleDownload('zip')}
          >
            {downloadingFormat === 'zip' ? t('db.downloading') : t('db.downloadZip')}
          </Button>
          <Button
            className={styles.secondaryBtn}
            isDisabled={!canDownload}
            onPress={() => void handleDownload('sqlite')}
          >
            {downloadingFormat === 'sqlite' ? t('db.downloading') : t('db.downloadSqlite')}
          </Button>
        </div>
        {downloadError ? (
          <div className={styles.error} role="alert">
            {t('db.downloadFailed', { reason: describeError(downloadError, t) })}
          </div>
        ) : null}
      </section>

      <CatalogImportCard canImport={canCatalogImport} />

      <section className={styles.card}>
        <h3>{t('db.restoreHeading')}</h3>
        <p className={styles.description}>{t('db.restoreDescription')}</p>

        <div className={styles.fileRow}>
          <label className={styles.fileLabel} htmlFor={fileInputId}>
            {t('db.chooseFile')}
          </label>
          <input
            ref={fileInputRef}
            id={fileInputId}
            className={styles.fileInput}
            type="file"
            accept=".sqlite,.zip,.sqlite.zip"
            disabled={isRestoring}
            onChange={handleFileChange}
          />
          {selectedFile ? (
            <div className={styles.selectedInfo}>
              {t('db.selectedFile', {
                name: selectedFile.name,
                size: formatBytes(selectedFile.size, locale),
              })}
            </div>
          ) : null}
        </div>

        <div className={styles.actions}>
          <Button
            className={styles.dangerBtn}
            isDisabled={!selectedFile || isRestoring}
            onPress={() => setConfirmOpen(true)}
          >
            {isRestoring ? t('db.restoring') : t('db.restoreAction')}
          </Button>
        </div>

        {restoreError ? (
          <div className={styles.error} role="alert">
            {t('db.restoreFailed', { reason: describeError(restoreError, t) })}
          </div>
        ) : null}

        {restoreResult ? (
          <output className={styles.success}>
            <p>
              {t('db.restoreSuccess', {
                tables: formatCount(restoreResult.tables, locale),
                gebiete: formatCount(restoreResult.counts.gebiete, locale),
                gipfel: formatCount(restoreResult.counts.gipfel, locale),
                wege: formatCount(restoreResult.counts.wege, locale),
                begehungen: formatCount(restoreResult.counts.begehungen, locale),
              })}
            </p>
            {restoreResult.previous_backup_created && restoreResult.previous_backup_filename ? (
              <p>
                {t('db.restorePreviousSaved', {
                  filename: restoreResult.previous_backup_filename,
                })}
              </p>
            ) : null}
          </output>
        ) : null}
      </section>

      <ModalOverlay
        className={styles.modalOverlay}
        isOpen={confirmOpen && selectedFile !== null}
        isDismissable={!isRestoring}
        onOpenChange={(open) => {
          if (!open && !isRestoring) setConfirmOpen(false)
        }}
      >
        <Modal className={styles.modal}>
          <Dialog role="alertdialog" className={styles.dialog}>
            <Heading slot="title" className={styles.dialogTitle}>
              {t('db.confirmTitle')}
            </Heading>
            {selectedFile ? (
              <p className={styles.description}>
                {t('db.confirmBody', {
                  name: selectedFile.name,
                  size: formatBytes(selectedFile.size, locale),
                })}
              </p>
            ) : null}
            <p className={styles.description}>{t('db.confirmPreviousNote')}</p>
            <div className={styles.dialogActions}>
              <Button
                className={styles.secondaryBtn}
                isDisabled={isRestoring}
                onPress={() => setConfirmOpen(false)}
              >
                {t('db.confirmCancel')}
              </Button>
              <Button
                className={styles.dangerBtn}
                isDisabled={isRestoring}
                onPress={() => void handleConfirmRestore()}
              >
                {isRestoring ? t('db.restoring') : t('db.confirmSubmit')}
              </Button>
            </div>
          </Dialog>
        </Modal>
      </ModalOverlay>
    </div>
  )
}
