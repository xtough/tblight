import { useGipfelDetail } from '../api/queries.ts'
import { useState, type ReactNode } from 'react'
import { Button } from 'react-aria-components'
import type { GipfelDetail, GipfelWeg } from '../api/types.ts'
import { MslIndicator, Rating, RouteGrade, Tag } from '../components/Badges.tsx'
import { OrderedTable } from '../components/OrderedTable.tsx'
import { DetailPanel, DetailSection, KeyValue, type DetailPanelMode } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatCoordinate, formatCount, formatRecurringInterval, orDash, qualityLabel, qualitySymbol } from '../domain/format.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import styles from './GipfelDetailPanel.module.css'
import editStyles from '../components/EditControls.module.css'
import { SummitEditor } from './SummitEditor.tsx'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import { HierarchyDeleteAction } from './HierarchyDeleteAction.tsx'
import type { MapPickSession } from './SummitMapView.tsx'

export interface ShowOnMapTarget {
  level: 'land' | 'region' | 'gebiet' | 'gruppe' | 'gipfel'
  landId?: number | null
  regionId?: number | null
  gebietId?: number | null
  gruppeId?: number | null
  gipfelId?: number | null
}

interface Props {
  id: number
  onClose: () => void
  onOpenWeg: (wegId: number) => void
  mode?: DetailPanelMode
  actions?: ReactNode
  onMoved?: (path: HierarchyPathSource) => void
  onDeleted?: () => void
  onShowOnMap?: (target: ShowOnMapTarget) => void
  isMapView?: boolean
  onMapPickSessionChange?: (session: MapPickSession | null) => void
}

function metadataItems(g: GipfelDetail, t: I18n['t'], locale: string): [string, ReactNode][] {
  const items: [string, ReactNode][] = []
  if (g.GIPFELTYP?.trim()) items.push([t('col.typ'), g.GIPFELTYP])
  if (g.QG != null) items.push([t('col.quality'), <Rating key="quality" value={g.QG} hint={qualityLabel(g.QG, t)} />])
  if (g.KINDF != null) items.push([t('detail.childFriendly'), <Rating key="children" value={g.KINDF} hint={g.KINDF_HINT} />])
  const latitude = formatCoordinate(g.GPS_B, locale)
  const longitude = formatCoordinate(g.GPS_L, locale)
  if (latitude !== null) items.push([t('detail.latitude'), latitude])
  if (longitude !== null) items.push([t('detail.longitude'), longitude])
  if (g.STATUS != null && g.STATUS > 0) {
    const season = formatRecurringInterval(g.SPERRDATAB, g.SPERRDATBIS, locale, { from: t('detail.from'), to: t('detail.until') })
    if (season) items.push([t('detail.season'), season])
  }
  return items
}

export function GipfelDetailPanel({
  id,
  onClose,
  onOpenWeg,
  mode = 'modal',
  actions,
  onMoved,
  onDeleted,
  onShowOnMap,
  isMapView = false,
  onMapPickSessionChange,
}: Props) {
  const { t, tn, locale } = useI18n()
  const query = useGipfelDetail(id)
  const g = query.data
  const [editing, setEditing] = useState<GipfelDetail | null>(null)

  const locationParts = [g?.GRUPPE, g?.GEBIET, g?.REGION].filter((part): part is string => Boolean(part))
  const closeEdit = () => {
    onMapPickSessionChange?.(null)
    setEditing(null)
  }

  return (
    <DetailPanel
      isOpen
      mode={mode}
      editing={editing !== null}
      actions={
        editing ? undefined : (
          <div className={editStyles.actions}>
            {actions}
            {onShowOnMap ? (
              <Button
                type="button"
                className={editStyles.button}
                isDisabled={!g?.ID}
                onPress={() => {
                  if (g?.ID) {
                    onShowOnMap({
                      level: 'gipfel',
                      landId: g.LAND_ID,
                      regionId: g.REGION_ID,
                      gebietId: g.GEBIET_ID,
                      gruppeId: g.GRUPPE_ID,
                      gipfelId: g.ID,
                    })
                  }
                }}
              >
                {t('map.showOnMap')}
              </Button>
            ) : null}
            <Button type="button" className={editStyles.button} isDisabled={!g?.ID} onPress={() => { if (g?.ID) setEditing(g) }}>{t('edit.edit')}</Button>
            {g?.ID ? <HierarchyDeleteAction entity="gipfel" id={g.ID} name={g.GIPFEL} onDeleted={onDeleted ?? onClose} /> : null}
          </div>
        )
      }
      onClose={onClose}
      title={g?.GIPFEL ?? (query.isPending ? t('state.loading') : t('gipfel.title'))}
      subtitle={
        g?.ID ? (
          <>
            {g.NAME2?.trim() ? <div>{g.NAME2}</div> : null}
            {locationParts.length ? locationParts.join(' · ') : `${orDash(g.GEBIET)} · ${orDash(g.REGION)}`}
            {g.H ? <div>{t('gipfel.height', { height: g.H })}</div> : null}
          </>
        ) : undefined
      }
    >
      {editing ? (
        <SummitEditor
          detail={editing}
          isMapView={isMapView}
          onMapPickSessionChange={onMapPickSessionChange}
          onCancel={closeEdit}
          onSaved={(path, moved) => {
            closeEdit()
            if (moved) onMoved?.(path)
          }}
        />
      ) : <QueryView query={query}>
        {(gipfel) => {
          if (!gipfel.ID) return <Empty>{t('gipfel.notFound')}</Empty>
          const items = metadataItems(gipfel, t, locale)
          const hasClosure = gipfel.STATUS != null && gipfel.STATUS > 0
          const hasProgress = (gipfel.OWNER_N_BEGEHUNGEN ?? 0) > 0
          const hasBadges = hasClosure || hasProgress || gipfel.B === 'T' || gipfel.X === 'T' || gipfel.PRIVAT === 'T'
          return (
            <>
              {hasBadges ? (
                <div className={styles.badges}>
                  {hasClosure ? <span className={styles.closureBadge}>{gipfel.STATUS_TEXT?.trim() || t('detail.closureUnknown')}</span> : null}
                  {gipfel.B === 'T' ? <Tag>{t('weg.flagNotable')}</Tag> : null}
                  {gipfel.X === 'T' ? <Tag>{t('weg.flagMarked')}</Tag> : null}
                  {gipfel.PRIVAT === 'T' ? <Tag>{t('weg.flagPrivate')}</Tag> : null}
                  {(gipfel.OWNER_GIPFEL_NR ?? 0) > 0 ? <Tag>{t('gipfel.ownerOrdinal', { count: formatCount(gipfel.OWNER_GIPFEL_NR!, locale) })}</Tag> : null}
                  {hasProgress ? <Tag>{tn('gipfel.ownerAscents', gipfel.OWNER_N_BEGEHUNGEN!)}</Tag> : null}
                </div>
              ) : null}
              {items.length ? <DetailSection title={t('detail.overview')}><KeyValue items={items} /></DetailSection> : null}
              <DetailSection title={t('gipfel.routes', { count: gipfel.wege.length })}>
                <OrderedTable<GipfelWeg>
                  position={(w) => ({ entity: 'wege', id: w.ID, parentId: id })}
                  textValue={(w) => orDash(w.WEG)}
                  label={t('gipfel.routesTable')}
                  rows={gipfel.wege}
                  rowKey={(w) => w.ID}
                  onRowClick={(w) => onOpenWeg(w.ID)}
                  columns={[
                    {
                      header: t('col.weg'),
                      cell: (w) => (
                        <>
                          {w.WEG} <MslIndicator source={w} />
                        </>
                      ),
                    },
                    {
                      header: t('col.grad'),
                      cell: (w) => (
                        <RouteGrade grdx={w.GRDX} text={w.GRAD_TEXT} grdspText={w.GRDSP_TEXT} grdo={w.GRDO} />
                      ),
                    },
                    {
                      header: t('col.quality'),
                      cell: (w) => (
                        <span title={qualityLabel(w.QW, t)}>{qualitySymbol(w.QW)}</span>
                      ),
                      className: 'nowrap',
                    },
                    { header: t('col.begehungenShort'), cell: (w) => w.N_BEGEHUNGEN },
                  ]}
                />
              </DetailSection>
              {gipfel.NOTIZ ? (
                <DetailSection title={t('detail.note')}>
                  <p>{gipfel.NOTIZ}</p>
                </DetailSection>
              ) : null}
            </>
          )
        }}
      </QueryView>}
    </DetailPanel>
  )
}
