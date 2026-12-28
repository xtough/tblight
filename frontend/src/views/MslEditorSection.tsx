import { useState } from 'react'
import { Button, Dialog, Heading, Modal, ModalOverlay } from 'react-aria-components'
import { useGradeUiaa } from '../api/queries.ts'
import type { MslStatus } from '../api/types.ts'
import { EditorChoice } from '../components/EditControls.tsx'
import styles from '../components/EditControls.module.css'
import {
  AID_GRADES,
  type MslDraftState,
  type MslField,
} from '../domain/multipitch.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

export function MslEditorSection({
  status,
  draft,
  baselineMode,
  isAlpineSummit,
  defaultOpen,
  onChange,
}: {
  status: MslStatus
  draft: MslDraftState
  baselineMode: MslDraftState['mode']
  isAlpineSummit: boolean
  defaultOpen: boolean
  onChange: (next: MslDraftState) => void
}) {
  const { t } = useI18n()
  const uiaa = useGradeUiaa()
  const [confirmRemove, setConfirmRemove] = useState(false)
  const [open, setOpen] = useState(defaultOpen)
  const [userToggled, setUserToggled] = useState(false)
  const isOpen = userToggled ? open : open || defaultOpen

  const uiaaRows = Array.isArray(uiaa.data) ? uiaa.data : []
  const uiaaOptions = uiaaRows.map((row) => ({
    id: row.GRDXUIAA,
    label: row.GRDUIAA?.trim() ? row.GRDUIAA : `#${row.GRDXUIAA}`,
  }))
  const aidOptions = AID_GRADES.map((grade) => ({ id: grade, label: `A${grade}` }))

  const setField = (field: MslField, value: string) => {
    onChange({
      ...draft,
      fields: { ...draft.fields, [field]: value },
    })
  }

  return (
    <details
      open={isOpen}
      onToggle={(event) => {
        const next = (event.currentTarget as HTMLDetailsElement).open
        if (next !== isOpen) {
          setUserToggled(true)
          setOpen(next)
        }
      }}
    >
      <summary>{t('msl.sectionTitle')}</summary>
      <div className={styles.form}>
        {status === 'unavailable' ? (
          <p className="text-dim">{t('msl.unavailableHint')}</p>
        ) : status === 'conflict' ? (
          <output className={styles.error}>
            {t('msl.conflictEditBlocked')}
          </output>
        ) : draft.mode === 'remove' ? (
          <div className={styles.form}>
            <output>{t('msl.removePendingNotice')}</output>
            <div className={styles.actions}>
              <Button
                type="button"
                className={styles.button}
                onPress={() => onChange({ ...draft, mode: 'edit' })}
              >
                {t('msl.undoRemove')}
              </Button>
            </div>
          </div>
        ) : (
          <>
            {isAlpineSummit && draft.mode === 'none' ? (
              <p className="text-dim">{t('msl.suggestedHint')}</p>
            ) : null}

            {baselineMode === 'none' ? (
              <label>
                <input
                  type="checkbox"
                  checked={draft.mode === 'edit'}
                  onChange={(e) =>
                    onChange({
                      ...draft,
                      mode: e.target.checked ? 'edit' : 'none',
                    })
                  }
                />{' '}
                {t('msl.optIn')}
              </label>
            ) : null}

            {draft.mode === 'edit' ? (
              <>
                <label className={styles.field}>
                  {t('msl.pitches')}
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={draft.fields.NSL}
                    onChange={(e) => setField('NSL', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.length')}
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={draft.fields.L}
                    onChange={(e) => setField('L', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.approachTime')}
                  <input
                    type="text"
                    inputMode="decimal"
                    placeholder={t('msl.hoursHint')}
                    value={draft.fields.TZ}
                    onChange={(e) => setField('TZ', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.climbingTime')}
                  <input
                    type="text"
                    inputMode="decimal"
                    placeholder={t('msl.hoursHint')}
                    value={draft.fields.TK}
                    onChange={(e) => setField('TK', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.descentTime')}
                  <input
                    type="text"
                    inputMode="decimal"
                    placeholder={t('msl.hoursHint')}
                    value={draft.fields.TA}
                    onChange={(e) => setField('TA', e.target.value)}
                  />
                </label>
                <EditorChoice
                  label={t('msl.uiaaGrade')}
                  value={draft.fields.GRDXUIAA}
                  options={uiaaOptions}
                  onChange={(value) => setField('GRDXUIAA', value)}
                />
                <EditorChoice
                  label={t('msl.obligatoryGrade')}
                  value={draft.fields.GRDXAUIAA}
                  options={uiaaOptions}
                  onChange={(value) => setField('GRDXAUIAA', value)}
                />
                <EditorChoice
                  label={t('msl.aidGrade')}
                  value={draft.fields.GRDAUIAA}
                  options={aidOptions}
                  onChange={(value) => setField('GRDAUIAA', value)}
                />
                <label className={styles.field}>
                  {t('msl.breakdown')}
                  <input
                    value={draft.fields.EINSTUFUNG}
                    onChange={(e) => setField('EINSTUFUNG', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.approachNote')}
                  <textarea
                    value={draft.fields.ZUSTIEG}
                    onChange={(e) => setField('ZUSTIEG', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.startNote')}
                  <textarea
                    value={draft.fields.EINSTIEG}
                    onChange={(e) => setField('EINSTIEG', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.descentNote')}
                  <textarea
                    value={draft.fields.ABSTIEG}
                    onChange={(e) => setField('ABSTIEG', e.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  {t('msl.protectionNote')}
                  <textarea
                    value={draft.fields.SICHERUNG}
                    onChange={(e) => setField('SICHERUNG', e.target.value)}
                  />
                </label>

                {baselineMode === 'edit' ? (
                  <div className={styles.actions}>
                    <Button
                      type="button"
                      className={`${styles.button} ${styles.danger}`}
                      onPress={() => setConfirmRemove(true)}
                    >
                      {t('msl.removeAction')}
                    </Button>
                  </div>
                ) : null}
              </>
            ) : null}
          </>
        )}
      </div>

      <ModalOverlay
        className={styles.overlay}
        isOpen={confirmRemove}
        isDismissable
        onOpenChange={setConfirmRemove}
      >
        <Modal>
          <Dialog className={styles.dialog}>
            <Heading slot="title">{t('msl.removeConfirmTitle')}</Heading>
            <p>{t('msl.removeConfirmBody')}</p>
            <div className={styles.actions}>
              <Button
                type="button"
                className={`${styles.button} ${styles.danger}`}
                onPress={() => {
                  setConfirmRemove(false)
                  onChange({ ...draft, mode: 'remove' })
                }}
              >
                {t('msl.removeConfirmSubmit')}
              </Button>
              <Button
                type="button"
                className={styles.button}
                onPress={() => setConfirmRemove(false)}
              >
                {t('edit.cancel')}
              </Button>
            </div>
          </Dialog>
        </Modal>
      </ModalOverlay>
    </details>
  )
}
