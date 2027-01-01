import { useNavigate } from '@tanstack/react-router'
import { useState, type ReactNode } from 'react'
import { Button } from 'react-aria-components'
import { useOwner, useWegDetail } from '../api/queries.ts'
import type { WegBegehung, WegDetail, WegVariantRef } from '../api/types.ts'
import { Grade, RouteGrade, Tag } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection, KeyValue, type DetailPanelMode } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatGuidebookSummary, orDash, qualityLabel } from '../domain/format.ts'
import { formatNodeKey } from '../domain/search.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import styles from './WegDetailPanel.module.css'
import editStyles from '../components/EditControls.module.css'
import { RouteEditor } from './RouteEditor.tsx'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import { HierarchyDeleteAction } from './HierarchyDeleteAction.tsx'
import { AscentEditor } from './AscentEditor.tsx'
import { MslDuplicateDeleteButton, WegMslSection } from './WegMslSection.tsx'

function ratingItems(weg: WegDetail, t: I18n['t']): [string, ReactNode][] {
  const items: [string, ReactNode][] = [[t('col.grad'), <Grade key="grad" grdx={weg.GRDX} text={weg.GRAD_TEXT} />]]
  if (weg.GRAD_OU_TEXT) {
    items.push([t('weg.withoutSupport'), <Grade key="ou" grdx={weg.GRDXOU} text={weg.GRAD_OU_TEXT} />])
  }
  if (weg.GRAD_RP_TEXT) {
    items.push([t('weg.redpoint'), <Grade key="rp" grdx={weg.GRDXRP} text={weg.GRAD_RP_TEXT} />])
  }
  if (weg.GRDSP_TEXT) {
    items.push([t('weg.jumpGrade'), <Grade key="sprung" grdx={null} text={weg.GRDSP_TEXT} />])
  }
  const grdo = weg.GRDO?.trim()
  if (grdo) {
    const scale = weg.SKALA?.trim() || weg.SKALA_AKZ?.trim() || null
    items.push([
      t('weg.originalGrade'),
      <span key="grdo">
        <Grade grdx={null} text={grdo} />
        {scale ? <span className="text-dim"> ({scale})</span> : null}
      </span>,
    ])
  }
  items.push([t('weg.quality'), qualityLabel(weg.QW, t)])
  if (weg.SI_AKZ || weg.SI_TEXT) {
    const siDisplay = [weg.SI_AKZ, weg.SI_TEXT].filter(Boolean).join(' ')
    items.push([t('weg.protectionRating'), siDisplay])
  }
  if (weg.EB_TEXT?.trim()) {
    items.push([t('weg.firstAscent'), weg.EB_TEXT.trim()])
  }
  if (weg.NR !== null && weg.NR !== undefined) {
    items.push([t('weg.guidebookNumber'), String(weg.NR)])
  }
  return items
}

function guidebookItems(weg: WegDetail, t: I18n['t']): [string, ReactNode][] {
  const items: [string, ReactNode][] = []
  const heini = formatGuidebookSummary({
    warning: weg.A_HEINI,
    ratingText: weg.W_HEINI_TEXT,
    gradText: weg.GRAD_HEINI_TEXT,
    gradOuText: weg.GRAD_OU_HEINI_TEXT,
    gradRpText: weg.GRAD_RP_HEINI_TEXT,
    grdspText: weg.GRDSP_HEINI_TEXT,
  })
  if (heini) items.push([t('weg.guidebookHeini'), heini])

  const kkf = formatGuidebookSummary({
    warning: weg.A_KKF,
    ratingText: weg.W_KKF_TEXT,
    classic: weg.W_KKF_KLASSIKER,
    classicLabel: t('weg.classic'),
    gradText: weg.GRAD_KKF_TEXT,
    gradOuText: weg.GRAD_OU_KKF_TEXT,
    gradRpText: weg.GRAD_RP_KKF_TEXT,
    grdspText: weg.GRDSP_KKF_TEXT,
  })
  if (kkf) items.push([t('weg.guidebookKkf'), kkf])
  return items
}

function VariantLinkButton({
  item,
  onSelect,
}: {
  item: WegVariantRef
  onSelect: (id: number) => void
}) {
  return (
    <button type="button" className={styles.variantBtn} onClick={() => onSelect(item.ID)}>
      <span>{orDash(item.WEG)}</span>
      <RouteGrade grdx={item.GRDX} text={item.GRAD_TEXT} grdspText={item.GRDSP_TEXT} grdo={item.GRDO} />
    </button>
  )
}

export function WegDetailPanel({
  id,
  onClose,
  onSelectWeg,
  mode = 'modal',
  actions,
  onMoved,
  onDeleted,
}: {
  id: number
  onClose: () => void
  onSelectWeg?: (wegId: number) => void
  mode?: DetailPanelMode
  actions?: ReactNode
  onMoved?: (path: HierarchyPathSource) => void
  onDeleted?: () => void
}) {
  const { t } = useI18n()
  const query = useWegDetail(id)
  const navigate = useNavigate()
  const w = query.data
  const [editing, setEditing] = useState<WegDetail | null>(null)
  const [creatingAscent, setCreatingAscent] = useState(false)
  const owner = useOwner()
  const subtitleParts = [w?.GIPFEL, w?.GRUPPE, w?.GEBIET, w?.REGION].filter((part): part is string => Boolean(part))
  const locationLine = w?.ID
    ? subtitleParts.length
      ? subtitleParts.join(' · ')
      : `${orDash(w.GIPFEL)} · ${orDash(w.GEBIET)} · ${orDash(w.REGION)}`
    : undefined

  const openLinkedWeg = (wegId: number) => {
    if (onSelectWeg) {
      onSelectWeg(wegId)
    } else {
      void navigate({ to: '/wege', search: { sel: formatNodeKey('weg', wegId) } })
    }
  }

  return (
    <DetailPanel
      isOpen
      mode={mode}
      editing={editing !== null || creatingAscent}
      actions={editing || creatingAscent ? undefined : <div className={editStyles.actions}>{actions}<Button type="button" className={editStyles.button} isDisabled={!w?.ID} onPress={() => setCreatingAscent(true)}>{t('edit.addAscent')}</Button><Button type="button" className={editStyles.button} isDisabled={!w?.ID} onPress={() => { if (w?.ID) setEditing(w) }}>{t('edit.edit')}</Button>{w?.ID ? <HierarchyDeleteAction entity="weg" id={w.ID} name={w.WEG ?? t('weg.title')} onDeleted={onDeleted ?? onClose} /> : null}</div>}
      onClose={onClose}
      title={w?.WEG ?? (query.isPending ? t('state.loading') : t('weg.title'))}
      subtitle={
        w?.ID ? (
          <>
            {w.NAME2?.trim() ? <div>{w.NAME2.trim()}</div> : null}
            <div>{locationLine}</div>
          </>
        ) : undefined
      }
    >
      {creatingAscent ? <AscentEditor routeId={id} ownerId={owner.data?.owner?.ID} onCancel={() => setCreatingAscent(false)} onSaved={(record) => { setCreatingAscent(false); void navigate({ to: '/begehungen', search: { beg: record.ID } }) }} /> : editing ? <RouteEditor detail={editing} onCancel={() => setEditing(null)} onSaved={(path, moved) => { setEditing(null); if (moved) onMoved?.(path) }} /> : <QueryView query={query}>
        {(weg) => {
          if (!weg.ID) return <Empty>{t('weg.notFound')}</Empty>

          const hasBadges =
            Boolean(weg.STATUS_TEXT) || weg.B === 'T' || weg.X === 'T' || weg.PRIVAT === 'T'
          const guidebooks = guidebookItems(weg, t)
          const hasAspect = Boolean(weg.AUSRICHTUNG_HR || weg.AUSRICHTUNG_TEXT)
          const secondaryTags = [
            ...weg.sicherung.map((s) => ({ key: `s-${s.SIART}`, text: s.SIART })),
            ...weg.anforderung.map((a) => ({ key: `a-${a.ANFORDERUNG}`, text: a.ANFORDERUNG })),
            ...weg.neigung.map((n) => ({ key: `n-${n.NEIGUNG}`, text: n.NEIGUNG })),
          ]
          const extraTags = [
            ...weg.lage.map((lg) => ({ key: `l-${lg.LAGE}`, text: lg.LAGE })),
            ...weg.eignung.map((e) => ({ key: `e-${e.EIGNUNG}`, text: e.EIGNUNG })),
            ...weg.info.map((i) => ({ key: `i-${i.INFO}`, text: i.INFO })),
          ]
          const hasVariants = Boolean(weg.parent_weg) || weg.varianten.length > 0

          return (
            <>
              {hasBadges ? (
                <div className={styles.badges}>
                  {weg.STATUS_TEXT ? (
                    <output className={styles.closureBadge}>{weg.STATUS_TEXT}</output>
                  ) : null}
                  {weg.B === 'T' ? <span className={styles.flagBadge}>{t('weg.flagNotable')}</span> : null}
                  {weg.X === 'T' ? <Tag>{t('weg.flagMarked')}</Tag> : null}
                  {weg.PRIVAT === 'T' ? <Tag>{t('weg.flagPrivate')}</Tag> : null}
                </div>
              ) : null}

              <DetailSection title={t('weg.rating')}>
                <KeyValue items={ratingItems(weg, t)} />
              </DetailSection>

              <WegMslSection
                weg={weg}
                conflictAction={(record) =>
                  record.ID != null ? (
                    <MslDuplicateDeleteButton wegId={weg.ID} mslId={record.ID} />
                  ) : null
                }
              />

              {guidebooks.length > 0 ? (
                <DetailSection title={t('weg.guidebooks')}>
                  <KeyValue items={guidebooks} />
                </DetailSection>
              ) : null}

              <DetailSection title={t('col.charakter')}>
                {hasAspect ? (
                  <KeyValue
                    items={[
                      [
                        t('weg.aspect'),
                        [weg.AUSRICHTUNG_HR, weg.AUSRICHTUNG_TEXT ? `(${weg.AUSRICHTUNG_TEXT})` : null]
                          .filter(Boolean)
                          .join(' '),
                      ],
                    ]}
                  />
                ) : null}
                <div className={styles.tagRow}>
                  {weg.charakter.length
                    ? weg.charakter.map((c) => <Tag key={c.CHARAKTER}>{c.CHARAKTER}</Tag>)
                    : !hasAspect && secondaryTags.length === 0 && extraTags.length === 0
                      ? '–'
                      : null}
                </div>
                {secondaryTags.length > 0 ? (
                  <div className={styles.tagRow}>
                    {secondaryTags.map((tag) => (
                      <Tag key={tag.key}>{tag.text}</Tag>
                    ))}
                  </div>
                ) : null}
                {extraTags.length > 0 ? (
                  <div className={styles.tagRow}>
                    {extraTags.map((tag) => (
                      <Tag key={tag.key}>{tag.text}</Tag>
                    ))}
                  </div>
                ) : null}
              </DetailSection>

              {hasVariants ? (
                <DetailSection title={t('weg.variantsHeading')}>
                  {weg.parent_weg ? (
                    <KeyValue
                      items={[
                        [
                          t('weg.variantOf'),
                          <VariantLinkButton
                            key="parent"
                            item={weg.parent_weg}
                            onSelect={openLinkedWeg}
                          />,
                        ],
                      ]}
                    />
                  ) : null}
                  {weg.varianten.length > 0 ? (
                    <ul className={styles.variantList} aria-label={t('weg.childVariants', { count: weg.varianten.length })}>
                      {weg.varianten.map((v) => (
                        <li key={v.ID}>
                          <VariantLinkButton item={v} onSelect={openLinkedWeg} />
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </DetailSection>
              ) : null}

              {weg.BESCHREIBUNG ? (
                <DetailSection title={t('weg.description')}>
                  <p className={styles.noteText}>{weg.BESCHREIBUNG}</p>
                </DetailSection>
              ) : null}
              {weg.CRUX ? (
                <DetailSection title={t('weg.crux')}>
                  <p className={styles.noteText}>{weg.CRUX}</p>
                </DetailSection>
              ) : null}
              {weg.TIPP ? (
                <DetailSection title={t('weg.tip')}>
                  <p className={styles.noteText}>{weg.TIPP}</p>
                </DetailSection>
              ) : null}
              {weg.NOTIZ ? (
                <DetailSection title={t('weg.note')}>
                  <p className={styles.noteText}>{weg.NOTIZ}</p>
                </DetailSection>
              ) : null}

              {weg.begehungen.length ? (
                <DetailSection title={t('weg.ascents', { count: weg.begehungen.length })}>
                  <DataTable<WegBegehung>
                    label={t('weg.ascentsTable')}
                    rows={weg.begehungen}
                    rowKey={(b) => b.ID}
                    rowClassName={(b) => (b.EIGENE ? undefined : 'foreign')}
                    onRowClick={(b) => void navigate({ to: '/begehungen', search: { beg: b.ID } })}
                    columns={[
                      {
                        header: t('col.datum'),
                        cell: (b) => (
                          <>
                            {orDash(b.DATUM)}
                            {b.EIGENE ? null : <Tag>{t('weg.foreign')}</Tag>}
                          </>
                        ),
                        className: 'nowrap',
                      },
                      { header: t('col.partner'), cell: (b) => orDash(b.PARTNER) },
                      { header: t('col.stil'), cell: (b) => <Tag>{b.STIL}</Tag> },
                    ]}
                  />
                </DetailSection>
              ) : null}
            </>
          )
        }}
      </QueryView>}
    </DetailPanel>
  )
}
