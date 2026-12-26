import { useQueryClient } from '@tanstack/react-query'
import { useId, useRef, useState } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import { downloadBackup, restoreBackup } from '../api/endpoints.ts'
import { useBackupStatus } from '../api/queries.ts'
import type { BackupFormat, BackupRestoreResult, BackupStatus } from '../api/types.ts'
import { describeError, QueryView } from '../components/StateViews.tsx'
import { formatBytes, formatCount, formatTimestamp } from '../domain/format.ts'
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
