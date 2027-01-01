import { useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Button } from 'react-aria-components'
import {
  queries,
  useGebietDetail,
  useGruppeDetail,
  useLandDetail,
  useRegionDetail,
} from '../api/queries.ts'
import type {
  ChildGipfelItem,
  LandDetail,
  RegionDetail,
  GebietDetail,
  GruppeDetail,
  LandRegionItem,
  RegionGebietItem,
  WegeTreeGruppeItem,
  HierarchyEntity,
} from '../api/types.ts'
import { Rating, Tag } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { OrderedTable } from '../components/OrderedTable.tsx'
import { DetailPanel, DetailSection, KeyValue, type DetailPanelMode } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatCount, qualityLabel } from '../domain/format.ts'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import type { HierarchyLevel, ParsedNodeKey } from '../domain/search.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { GipfelDetailPanel, type ShowOnMapTarget } from './GipfelDetailPanel.tsx'
import type { MapPickSession } from './SummitMapView.tsx'
import { WegDetailPanel } from './WegDetailPanel.tsx'
import { entityLabel } from './HierarchyCreatePanel.tsx'
import editStyles from '../components/EditControls.module.css'
import { UpperHierarchyEditor } from './UpperHierarchyEditor.tsx'
import { HierarchyDeleteAction } from './HierarchyDeleteAction.tsx'

type SelectNode = (level: HierarchyLevel, id: number) => void

function LandDetailPane({
  id,
  mode,
  onClose,
  onSelect,
  actions,
  onMoved,
  onDeleted,
  onShowOnMap,
}: {
  id: number
  mode: DetailPanelMode
  onClose: () => void
  onSelect: SelectNode
  actions?: ReactNode
  onMoved?: (path: HierarchyPathSource) => void
  onDeleted?: () => void
  onShowOnMap?: (target: ShowOnMapTarget) => void
}) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const query = useLandDetail(id)
  const d = query.data
  const [editing, setEditing] = useState<LandDetail | null>(null)

  return (
    <DetailPanel
      isOpen
      mode={mode}
      editing={editing !== null}
      actions={editing ? undefined : <div className={editStyles.actions}>{actions}{onShowOnMap ? <Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) onShowOnMap({ level: 'land', landId: d.ID }) }}>{t('map.showOnMap')}</Button> : null}<Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) setEditing(d) }}>{t('edit.edit')}</Button>{d?.ID ? <HierarchyDeleteAction entity="land" id={d.ID} name={d.LAND} onDeleted={onDeleted ?? onClose} /> : null}</div>}
      onClose={onClose}
      title={d?.LAND ?? (query.isPending ? t('state.loading') : t('land.title'))}
      subtitle={d?.ID && d.NKZ ? d.NKZ : undefined}
    >
      {editing ? <UpperHierarchyEditor request={{ entity: 'land', detail: editing }} onCancel={() => setEditing(null)} onSaved={(path, moved) => { setEditing(null); if (moved) onMoved?.(path) }} /> : <QueryView query={query}>
        {(land) =>
          !land.ID ? (
            <Empty>{t('land.notFound')}</Empty>
          ) : (
            <>
              <DetailSection title={t('detail.overview')}>
                <KeyValue
                  items={[
                    ...(land.NKZ ? [[t('detail.countryCode'), land.NKZ] as [string, ReactNode]] : []),
                    [t('col.region'), fmt(land.N_REGIONEN)],
                    [t('col.gebiete'), fmt(land.N_GEBIETE)],
                    [t('col.gipfelCount'), fmt(land.N_GIPFEL)],
                    [t('col.routen'), fmt(land.N_WEGE)],
                    [t('col.begehungen'), fmt(land.N_BEGEHUNGEN)],
                  ]}
                />
              </DetailSection>

              {land.regionen.length ? (
                <DetailSection title={t('detail.regions', { count: land.regionen.length })}>
                  <OrderedTable<LandRegionItem>
                    position={(r) => ({ entity: 'regionen', id: r.ID, parentId: id })}
                    textValue={(r) => r.REGION}
                    label={t('detail.regionsTable')}
                    rows={land.regionen}
                    rowKey={(r) => r.ID}
                    onRowClick={(r) => onSelect('region', r.ID)}
                    columns={[
                      { header: t('col.region'), cell: (r) => <strong>{r.REGION}</strong> },
                      { header: t('col.gebiete'), cell: (r) => fmt(r.N_GEBIETE) },
                      { header: t('col.routen'), cell: (r) => fmt(r.N_WEGE) },
                    ]}
                  />
                </DetailSection>
              ) : null}
            </>
          )
        }
      </QueryView>}
    </DetailPanel>
  )
}

function RegionDetailPane({
  id,
  mode,
  onClose,
  onSelect,
  actions,
  onMoved,
  onDeleted,
  onShowOnMap,
}: {
  id: number
  mode: DetailPanelMode
  onClose: () => void
  onSelect: SelectNode
  actions?: ReactNode
  onMoved?: (path: HierarchyPathSource) => void
  onDeleted?: () => void
  onShowOnMap?: (target: ShowOnMapTarget) => void
}) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const query = useRegionDetail(id)
  const d = query.data
  const [editing, setEditing] = useState<RegionDetail | null>(null)

  return (
    <DetailPanel
      isOpen
      mode={mode}
      editing={editing !== null}
      actions={editing ? undefined : <div className={editStyles.actions}>{actions}{onShowOnMap ? <Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) onShowOnMap({ level: 'region', landId: d.LAND_ID, regionId: d.ID }) }}>{t('map.showOnMap')}</Button> : null}<Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) setEditing(d) }}>{t('edit.edit')}</Button>{d?.ID ? <HierarchyDeleteAction entity="region" id={d.ID} name={d.REGION} onDeleted={onDeleted ?? onClose} /> : null}</div>}
      onClose={onClose}
      title={d?.REGION ?? (query.isPending ? t('state.loading') : t('region.title'))}
      subtitle={d?.ID && d.LAND ? d.LAND : undefined}
    >
      {editing ? <UpperHierarchyEditor request={{ entity: 'region', detail: editing }} onCancel={() => setEditing(null)} onSaved={(path, moved) => { setEditing(null); if (moved) onMoved?.(path) }} /> : <QueryView query={query}>
        {(region) =>
          !region.ID ? (
            <Empty>{t('region.notFound')}</Empty>
          ) : (
            <>
              <DetailSection title={t('detail.overview')}>
                <KeyValue
                  items={[
                    ...(region.NAME2 ? [[t('detail.altName'), region.NAME2] as [string, ReactNode]] : []),
                    [t('col.gebiete'), fmt(region.N_GEBIETE)],
                    [t('col.gipfelCount'), fmt(region.N_GIPFEL)],
                    [t('col.routen'), fmt(region.N_WEGE)],
                    [t('col.begehungen'), fmt(region.N_BEGEHUNGEN)],
                  ]}
                />
                {region.B === 'T' ? <Tag>{t('weg.flagNotable')}</Tag> : null}
              </DetailSection>

              {region.NOTIZ ? (
                <DetailSection title={t('detail.note')}>
                  <p>{region.NOTIZ}</p>
                </DetailSection>
              ) : null}

              {region.gebiete.length ? (
                <DetailSection title={t('detail.areas', { count: region.gebiete.length })}>
                  <OrderedTable<RegionGebietItem>
                    position={(g) => ({ entity: 'gebiete', id: g.ID, parentId: id })}
                    textValue={(g) => g.GEBIET}
                    label={t('detail.areasTable')}
                    rows={region.gebiete}
                    rowKey={(g) => g.ID}
                    onRowClick={(g) => onSelect('gebiet', g.ID)}
                    columns={[
                      { header: t('col.gebiet'), cell: (g) => <strong>{g.GEBIET}</strong> },
                      { header: t('col.gipfelCount'), cell: (g) => fmt(g.N_GIPFEL) },
                      { header: t('col.routen'), cell: (g) => fmt(g.N_WEGE) },
                    ]}
                  />
                </DetailSection>
              ) : null}
            </>
          )
        }
      </QueryView>}
    </DetailPanel>
  )
}

function SummitChildTable({
  rows,
  onSelect,
  areaId,
  groupId = null,
}: {
  rows: ChildGipfelItem[]
  onSelect: SelectNode
  areaId: number | null
  groupId?: number | null
}) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  return (
    <OrderedTable<ChildGipfelItem>
      position={(g) => areaId == null ? null : ({ entity: 'gipfel', id: g.ID, parentId: areaId, gruppeId: groupId })}
      textValue={(g) => g.GIPFEL}
      label={t('detail.summitsTable')}
      rows={rows}
      rowKey={(g) => g.ID}
      onRowClick={(g) => onSelect('gipfel', g.ID)}
      columns={[
        {
          header: t('col.gipfel'),
          cell: (g) => (
            <>
              <strong>{g.GIPFEL}</strong>
              {g.NAME2 ? (
                <>
                  <br />
                  <small className="text-dim">{g.NAME2}</small>
                </>
              ) : null}
            </>
          ),
        },
        { header: t('col.typ'), cell: (g) => <Tag>{g.GIPFELTYP}</Tag> },
        { header: t('col.routen'), cell: (g) => fmt(g.N_WEGE) },
        { header: t('col.begehungenShort'), cell: (g) => fmt(g.N_BEGEHUNGEN) },
      ]}
    />
  )
}

function GebietDetailPane({
  id,
  mode,
  onClose,
  onSelect,
  actions,
  onMoved,
  onDeleted,
  onShowOnMap,
}: {
  id: number
  mode: DetailPanelMode
  onClose: () => void
  onSelect: SelectNode
  actions?: ReactNode
  onMoved?: (path: HierarchyPathSource) => void
  onDeleted?: () => void
  onShowOnMap?: (target: ShowOnMapTarget) => void
}) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const query = useGebietDetail(id)
  const d = query.data
  const [editing, setEditing] = useState<GebietDetail | null>(null)
  const subtitleParts = [d?.REGION, d?.LAND].filter((p): p is string => Boolean(p))

  return (
    <DetailPanel
      isOpen
      mode={mode}
      editing={editing !== null}
      actions={editing ? undefined : <div className={editStyles.actions}>{actions}{onShowOnMap ? <Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) onShowOnMap({ level: 'gebiet', landId: d.LAND_ID, regionId: d.REGION_ID, gebietId: d.ID }) }}>{t('map.showOnMap')}</Button> : null}<Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) setEditing(d) }}>{t('edit.edit')}</Button>{d?.ID ? <HierarchyDeleteAction entity="gebiet" id={d.ID} name={d.GEBIET} onDeleted={onDeleted ?? onClose} /> : null}</div>}
      onClose={onClose}
      title={d?.GEBIET ?? (query.isPending ? t('state.loading') : t('gebiet.title'))}
      subtitle={d?.ID && subtitleParts.length ? subtitleParts.join(' · ') : undefined}
    >
      {editing ? <UpperHierarchyEditor request={{ entity: 'gebiet', detail: editing }} onCancel={() => setEditing(null)} onSaved={(path, moved) => { setEditing(null); if (moved) onMoved?.(path) }} /> : <QueryView query={query}>
        {(gebiet) =>
          !gebiet.ID ? (
            <Empty>{t('gebiet.notFound')}</Empty>
          ) : (
            <>
              <DetailSection title={t('detail.overview')}>
                <KeyValue
                  items={[
                    ...(gebiet.NAME2 ? [[t('detail.altName'), gebiet.NAME2] as [string, ReactNode]] : []),
                    ...(gebiet.Q != null ? [[t('col.quality'), <Rating key="quality" value={gebiet.Q} hint={qualityLabel(gebiet.Q, t)} />] as [string, ReactNode]] : []),
                    ...(gebiet.GESTEIN ? [[t('detail.rockType'), gebiet.GESTEIN] as [string, ReactNode]] : []),
                    ...(gebiet.SKALA || gebiet.SKALA_AKZ
                      ? [[t('detail.scale'), gebiet.SKALA || gebiet.SKALA_AKZ] as [string, ReactNode]]
                      : []),
                    [t('col.gipfelCount'), fmt(gebiet.N_GIPFEL)],
                    [t('col.routen'), fmt(gebiet.N_WEGE)],
                    [t('col.begehungen'), fmt(gebiet.N_BEGEHUNGEN)],
                  ]}
                />
                {gebiet.B === 'T' ? <Tag>{t('weg.flagNotable')}</Tag> : null}
              </DetailSection>

              {gebiet.NOTIZ ? (
                <DetailSection title={t('detail.note')}>
                  <p>{gebiet.NOTIZ}</p>
                </DetailSection>
              ) : null}

              {gebiet.gruppen.length ? (
                <DetailSection title={t('detail.groups', { count: gebiet.gruppen.length })}>
                  <DataTable<WegeTreeGruppeItem>
                    label={t('detail.groupsTable')}
                    rows={gebiet.gruppen}
                    rowKey={(gr) => gr.ID}
                    onRowClick={(gr) => onSelect('gruppe', gr.ID)}
                    columns={[
                      { header: t('col.gruppe'), cell: (gr) => <strong>{gr.GRUPPE}</strong> },
                      { header: t('col.gipfelCount'), cell: (gr) => fmt(gr.N_GIPFEL) },
                      { header: t('col.routen'), cell: (gr) => fmt(gr.N_WEGE) },
                    ]}
                  />
                </DetailSection>
              ) : null}

              {gebiet.gipfel.length ? (
                <DetailSection
                  title={
                    gebiet.gruppen.length
                      ? t('detail.ungroupedSummits', { count: gebiet.gipfel.length })
                      : t('detail.summits', { count: gebiet.gipfel.length })
                  }
                >
                  <SummitChildTable rows={gebiet.gipfel} onSelect={onSelect} areaId={gebiet.ID} />
                </DetailSection>
              ) : null}
            </>
          )
        }
      </QueryView>}
    </DetailPanel>
  )
}

function GruppeDetailPane({
  id,
  mode,
  onClose,
  onSelect,
  actions,
  onMoved,
  onDeleted,
  onShowOnMap,
}: {
  id: number
  mode: DetailPanelMode
  onClose: () => void
  onSelect: SelectNode
  actions?: ReactNode
  onMoved?: (path: HierarchyPathSource) => void
  onDeleted?: () => void
  onShowOnMap?: (target: ShowOnMapTarget) => void
}) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const query = useGruppeDetail(id)
  const d = query.data
  const [editing, setEditing] = useState<GruppeDetail | null>(null)
  const subtitleParts = [d?.GEBIET, d?.REGION].filter((p): p is string => Boolean(p))

  return (
    <DetailPanel
      isOpen
      mode={mode}
      editing={editing !== null}
      actions={editing ? undefined : <div className={editStyles.actions}>{actions}{onShowOnMap ? <Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) onShowOnMap({ level: 'gruppe', landId: d.LAND_ID, regionId: d.REGION_ID, gebietId: d.GEBIET_ID, gruppeId: d.ID }) }}>{t('map.showOnMap')}</Button> : null}<Button type="button" className={editStyles.button} isDisabled={!d?.ID} onPress={() => { if (d?.ID) setEditing(d) }}>{t('edit.edit')}</Button>{d?.ID ? <HierarchyDeleteAction entity="gruppe" id={d.ID} name={d.GRUPPE} onDeleted={onDeleted ?? onClose} /> : null}</div>}
      onClose={onClose}
      title={d?.GRUPPE ?? (query.isPending ? t('state.loading') : t('gruppe.title'))}
      subtitle={d?.ID && subtitleParts.length ? subtitleParts.join(' · ') : undefined}
    >
      {editing ? <UpperHierarchyEditor request={{ entity: 'gruppe', detail: editing }} onCancel={() => setEditing(null)} onSaved={(path, moved) => { setEditing(null); if (moved) onMoved?.(path) }} /> : <QueryView query={query}>
        {(gruppe) =>
          !gruppe.ID ? (
            <Empty>{t('gruppe.notFound')}</Empty>
          ) : (
            <>
              <DetailSection title={t('detail.overview')}>
                <KeyValue
                  items={[
                    ...(gruppe.QGR != null ? [[t('col.quality'), <Rating key="quality" value={gruppe.QGR} hint={qualityLabel(gruppe.QGR, t)} />] as [string, ReactNode]] : []),
                    ...(gruppe.KINDFGR != null ? [[t('detail.childFriendly'), <Rating key="children" value={gruppe.KINDFGR} hint={gruppe.KINDFGR_HINT} />] as [string, ReactNode]] : []),
                    [t('col.gipfelCount'), fmt(gruppe.N_GIPFEL)],
                    [t('col.routen'), fmt(gruppe.N_WEGE)],
                    [t('col.begehungen'), fmt(gruppe.N_BEGEHUNGEN)],
                  ]}
                />
                {gruppe.B === 'T' ? <Tag>{t('weg.flagNotable')}</Tag> : null}
              </DetailSection>

              {gruppe.NOTIZ ? (
                <DetailSection title={t('detail.note')}>
                  <p>{gruppe.NOTIZ}</p>
                </DetailSection>
              ) : null}

              {gruppe.gipfel.length ? (
                <DetailSection title={t('detail.summits', { count: gruppe.gipfel.length })}>
                  <SummitChildTable rows={gruppe.gipfel} onSelect={onSelect} areaId={gruppe.GEBIET_ID} groupId={gruppe.ID} />
                </DetailSection>
              ) : null}
            </>
          )
        }
      </QueryView>}
    </DetailPanel>
  )
}

export function HierarchyDetailPane({
  selected,
  onClose,
  onSelect,
  mode = 'responsive',
  onCreateChild,
  onMoved,
  onDeleted,
  onShowOnMap,
  isMapView = false,
  onMapPickSessionChange,
}: {
  selected: ParsedNodeKey
  onClose: () => void
  onSelect: SelectNode
  mode?: DetailPanelMode
  onCreateChild?: (entity: HierarchyEntity) => void
  onMoved?: (path: HierarchyPathSource) => void
  onDeleted?: () => void
  onShowOnMap?: (target: ShowOnMapTarget) => void
  isMapView?: boolean
  onMapPickSessionChange?: (session: MapPickSession | null) => void
}) {
  const { t } = useI18n()
  const children: Record<HierarchyLevel, HierarchyEntity[]> = { land: ['region'], region: ['gebiet'], gebiet: ['gruppe', 'gipfel'], gruppe: ['gipfel'], gipfel: ['weg'], weg: [] }
  const actions = onCreateChild ? <fieldset className={editStyles.actions} aria-label={t('edit.childActions')}>
    {children[selected.level].map((entity) => <Button key={entity} type="button" className={editStyles.button} onPress={() => onCreateChild(entity)}>{t('edit.addEntity', { entity: entityLabel(t, entity) })}</Button>)}
  </fieldset> : undefined
  switch (selected.level) {
    case 'land':
      return <LandDetailPane key={selected.id} id={selected.id} mode={mode} onClose={onClose} onSelect={onSelect} actions={actions} onMoved={onMoved} onDeleted={onDeleted} onShowOnMap={onShowOnMap} />
    case 'region':
      return <RegionDetailPane key={selected.id} id={selected.id} mode={mode} onClose={onClose} onSelect={onSelect} actions={actions} onMoved={onMoved} onDeleted={onDeleted} onShowOnMap={onShowOnMap} />
    case 'gebiet':
      return <GebietDetailPane key={selected.id} id={selected.id} mode={mode} onClose={onClose} onSelect={onSelect} actions={actions} onMoved={onMoved} onDeleted={onDeleted} onShowOnMap={onShowOnMap} />
    case 'gruppe':
      return <GruppeDetailPane key={selected.id} id={selected.id} mode={mode} onClose={onClose} onSelect={onSelect} actions={actions} onMoved={onMoved} onDeleted={onDeleted} onShowOnMap={onShowOnMap} />
    case 'gipfel':
      return (
        <GipfelDetailPanel
          onDeleted={onDeleted}
          key={selected.id}
          onMoved={onMoved}
          onShowOnMap={onShowOnMap}
          isMapView={isMapView}
          onMapPickSessionChange={onMapPickSessionChange}
          actions={actions}
          id={selected.id}
          mode={mode}
          onClose={onClose}
          onOpenWeg={(wegId) => onSelect('weg', wegId)}
        />
      )
    case 'weg':
      return (
        <WegDetailPanel
          onDeleted={onDeleted}
          key={selected.id}
          onMoved={onMoved}
          actions={actions}
          id={selected.id}
          mode={mode}
          onClose={onClose}
          onSelectWeg={(wegId) => onSelect('weg', wegId)}
        />
      )
  }
}

/**
 * Resolves the full geographic ancestor path for the currently selected node from
 * the shared TanStack Query cache (zero extra HTTP requests).
 */
export function useSelectedHierarchyPath(selected: ParsedNodeKey | undefined): HierarchyPathSource | undefined {
  const landQ = useQuery({ ...queries.landDetail(selected?.id ?? 0), enabled: selected?.level === 'land' })
  const regionQ = useQuery({ ...queries.regionDetail(selected?.id ?? 0), enabled: selected?.level === 'region' })
  const gebietQ = useQuery({ ...queries.gebietDetail(selected?.id ?? 0), enabled: selected?.level === 'gebiet' })
  const gruppeQ = useQuery({ ...queries.gruppeDetail(selected?.id ?? 0), enabled: selected?.level === 'gruppe' })
  const gipfelQ = useQuery({ ...queries.gipfelDetail(selected?.id ?? 0), enabled: selected?.level === 'gipfel' })
  const wegQ = useQuery({ ...queries.wegDetail(selected?.id ?? 0), enabled: selected?.level === 'weg' })

  if (!selected) return undefined

  switch (selected.level) {
    case 'land': {
      const d = landQ.data
      return d?.ID ? { landId: d.ID, landName: d.LAND } : undefined
    }
    case 'region': {
      const d = regionQ.data
      return d?.ID ? { landId: d.LAND_ID, landName: d.LAND, regionId: d.ID, regionName: d.REGION } : undefined
    }
    case 'gebiet': {
      const d = gebietQ.data
      return d?.ID
        ? {
            landId: d.LAND_ID,
            landName: d.LAND,
            regionId: d.REGION_ID,
            regionName: d.REGION,
            gebietId: d.ID,
            gebietName: d.GEBIET,
          }
        : undefined
    }
    case 'gruppe': {
      const d = gruppeQ.data
      return d?.ID
        ? {
            landId: d.LAND_ID,
            landName: d.LAND,
            regionId: d.REGION_ID,
            regionName: d.REGION,
            gebietId: d.GEBIET_ID,
            gebietName: d.GEBIET,
            gruppeId: d.ID,
            gruppeName: d.GRUPPE,
          }
        : undefined
    }
    case 'gipfel': {
      const d = gipfelQ.data
      return d?.ID
        ? {
            landId: d.LAND_ID,
            landName: d.LAND,
            regionId: d.REGION_ID,
            regionName: d.REGION,
            gebietId: d.GEBIET_ID,
            gebietName: d.GEBIET,
            gruppeId: d.GRUPPE_ID,
            gruppeName: d.GRUPPE,
            gipfelId: d.ID,
            gipfelName: d.GIPFEL,
          }
        : undefined
    }
    case 'weg': {
      const d = wegQ.data
      return d?.ID
        ? {
            landId: d.LAND_ID,
            landName: d.LAND,
            regionId: d.REGION_ID,
            regionName: d.REGION,
            gebietId: d.GEBIET_ID,
            gebietName: d.GEBIET,
            gruppeId: d.GRUPPE_ID,
            gruppeName: d.GRUPPE,
            gipfelId: d.GIPFEL_ID,
            gipfelName: d.GIPFEL,
            wegId: d.ID,
            wegName: d.WEG,
          }
        : undefined
    }
  }
}
