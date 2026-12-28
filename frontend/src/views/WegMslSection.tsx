import { useState, type ReactNode } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import { useDeleteWegMslDuplicate } from '../api/queries.ts'
import type { WegDetail, WegMslRecord } from '../api/types.ts'
import { KeyValue } from '../components/DetailPanel.tsx'
import { EditorError } from '../components/EditControls.tsx'
import editStyles from '../components/EditControls.module.css'
import { useEditorGuard } from '../components/EditorGuard.tsx'
import {
  formatMslGrade,
  formatMslHours,
  hasPopulatedMslFields,
  shouldShowMslSection,
} from '../domain/multipitch.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import styles from './WegDetailPanel.module.css'

function mslRecordItems(record: WegMslRecord, t: I18n['t']): [string, ReactNode][] {
  const items: [string, ReactNode][] = []
  if (record.NSL != null) items.push([t('msl.pitches'), String(record.NSL)])
  if (record.L != null) items.push([t('msl.length'), `${record.L} ${t('msl.lengthShort')}`])
  const tz = formatMslHours(record.TZ)
  if (tz) items.push([t('msl.approachTime'), tz])
  const tk = formatMslHours(record.TK)
  if (tk) items.push([t('msl.climbingTime'), tk])
  const ta = formatMslHours(record.TA)
  if (ta) items.push([t('msl.descentTime'), ta])
  const grade = formatMslGrade(record)
  if (grade) items.push([t('msl.gradeSummary'), <span key="uiaa" className="grade">{grade}</span>])
  if (record.EINSTUFUNG?.trim()) items.push([t('msl.breakdown'), record.EINSTUFUNG.trim()])
  return items
}

function mslRecordNotes(record: WegMslRecord, t: I18n['t']): [string, string][] {
  const notes: [string, string][] = []
  if (record.ZUSTIEG?.trim()) notes.push([t('msl.approachNote'), record.ZUSTIEG])
  if (record.EINSTIEG?.trim()) notes.push([t('msl.startNote'), record.EINSTIEG])
  if (record.ABSTIEG?.trim()) notes.push([t('msl.descentNote'), record.ABSTIEG])
  if (record.SICHERUNG?.trim()) notes.push([t('msl.protectionNote'), record.SICHERUNG])
  return notes
}

function MslRecordContent({ record }: { record: WegMslRecord }) {
  const { t } = useI18n()
  const items = mslRecordItems(record, t)
  const notes = mslRecordNotes(record, t)
  if (!hasPopulatedMslFields(record)) {
    return <p className="text-dim">{t('msl.emptyMeta')}</p>
  }
  return (
    <>
      {items.length > 0 ? <KeyValue items={items} /> : null}
      {notes.map(([label, text]) => (
        <div key={label} className={styles.mslNoteBlock}>
          <span className={styles.mslNoteLabel}>{label}</span>
          <p className={styles.noteText}>{text}</p>
        </div>
      ))}
    </>
  )
}

export function MslDuplicateDeleteButton({
  wegId,
  mslId,
}: {
  wegId: number
  mslId: number
}) {
  const { t } = useI18n()
  const remove = useDeleteWegMslDuplicate()
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const guard = useEditorGuard(false, remove.isPending)

  const close = () => {
    if (remove.isPending) return
    setOpen(false)
    setError(null)
  }

  const confirm = async () => {
    setError(null)
    try {
      await remove.mutateAsync({ wegId, mslId })
      guard.acceptChanges()
      setOpen(false)
    } catch (failure) {
      setError(failure)
    }
  }

  return (
    <>
      <Button
        type="button"
        className={`${editStyles.button} ${editStyles.danger}`}
        onPress={() => setOpen(true)}
      >
        {t('msl.conflictDeleteAction', { id: mslId })}
      </Button>
      <ModalOverlay
        className={editStyles.overlay}
        isOpen={open}
        isDismissable={!remove.isPending}
        isKeyboardDismissDisabled={remove.isPending}
        onOpenChange={(next) => {
          if (!next) close()
        }}
      >
        <Modal>
          <Dialog className={editStyles.dialog}>
            <Heading slot="title">{t('msl.conflictConfirmTitle', { id: mslId })}</Heading>
            <p>{t('msl.conflictConfirmBody', { id: mslId })}</p>
            <EditorError error={error} />
            <div className={editStyles.actions}>
              <Button
                type="button"
                className={`${editStyles.button} ${editStyles.danger}`}
                isDisabled={remove.isPending}
                onPress={() => {
                  void confirm()
                }}
              >
                {t(remove.isPending ? 'edit.deleting' : 'msl.conflictConfirmSubmit')}
              </Button>
              <Button
                type="button"
                className={editStyles.button}
                isDisabled={remove.isPending}
                onPress={close}
              >
                {t('edit.cancel')}
              </Button>
            </div>
          </Dialog>
        </Modal>
      </ModalOverlay>
    </>
  )
}

export function WegMslSection({
  weg,
  conflictAction,
}: {
  weg: WegDetail
  conflictAction?: (record: WegMslRecord) => ReactNode
}) {
  const { t } = useI18n()
  if (!shouldShowMslSection(weg)) return null

  const typeLabel = weg.TYP_TEXT?.trim() || (weg.TYP != null ? `#${weg.TYP}` : null)

  return (
    <details open className={styles.mslSection}>
      <summary className={styles.mslSummary}>{t('msl.sectionTitle')}</summary>
      <div className={styles.mslBody}>
        {typeLabel ? <KeyValue items={[[t('msl.routeType'), typeLabel]]} /> : null}

        {weg.msl.status === 'single' && weg.msl.records[0] ? (
          <MslRecordContent record={weg.msl.records[0]} />
        ) : weg.msl.status === 'conflict' ? (
          <div className={styles.mslConflictBox} role="alert">
            <strong>{t('msl.conflictHeading', { count: weg.msl.records.length })}</strong>
            <p className={styles.noteText}>{t('msl.conflictHint')}</p>
            {weg.msl.records.map((record, index) => (
              <div key={record.ID ?? `no-id-${index}`} className={styles.mslConflictCard}>
                <div className={styles.mslConflictHeader}>
                  <span>
                    {record.ID != null
                      ? t('msl.conflictRecordTitle', { id: record.ID })
                      : t('msl.conflictRecordNoId')}
                  </span>
                  {conflictAction?.(record)}
                </div>
                <MslRecordContent record={record} />
              </div>
            ))}
          </div>
        ) : (
          <p className="text-dim">{t('msl.emptyMeta')}</p>
        )}
      </div>
    </details>
  )
}
