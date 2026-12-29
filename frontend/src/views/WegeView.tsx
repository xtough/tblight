import { useNavigate } from '@tanstack/react-router'
import { lazy, Suspense, useState } from 'react'
import { Button, Checkbox, ToggleButton, ToggleButtonGroup } from 'react-aria-components'
import { useGebiete, useGrades, useLaender, useOwner, useRegionen, useWege } from '../api/queries.ts'
import type { Gebiet, GipfelMapParams, HierarchyEntity, Land, Region, WegeFilterParams, WegListItem } from '../api/types.ts'
import { MslIndicator, RouteGrade, TagList } from '../components/Badges.tsx'
import { OrderedTable } from '../components/OrderedTable.tsx'
import { FilterBar, PrimaryButton, SearchField, SelectField } from '../components/FilterBar.tsx'
import { HierarchyBreadcrumb } from '../components/HierarchyBreadcrumb.tsx'
import { Paginator } from '../components/Paginator.tsx'
import { QueryView } from '../components/StateViews.tsx'
import { orDash, qualityLabel, qualitySymbol } from '../domain/format.ts'
import {
  ancestorExpandedKeys,
  buildBreadcrumbSegments,
  searchForBreadcrumbClick,
  type HierarchyPathSource,
} from '../domain/hierarchy.ts'
import {
  formatNodeKey,
  parseNodeKey,
  type HierarchyLevel,
  type HierarchyNodeKey,
  type WegeSearch,
  type WegeViewMode,
} from '../domain/search.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { wegeRoute } from '../router.tsx'
import { HierarchyDetailPane, useSelectedHierarchyPath } from './HierarchyDetailPane.tsx'
import type { ShowOnMapTarget } from './GipfelDetailPanel.tsx'
import type { MapPickSession } from './SummitMapView.tsx'
import { WegeTree } from './WegeTree.tsx'
import styles from './WegeView.module.css'
import { HierarchyCreatePanel, type CreationContext } from './HierarchyCreatePanel.tsx'
import { searchAfterMove } from '../domain/hierarchy-edit.ts'
import editStyles from '../components/EditControls.module.css'
import { useEditGuard } from '../components/EditorGuard.tsx'

const SummitMapView = lazy(() => import('./SummitMapView.tsx'))

const PAGE_SIZE = 50

type WegeFilter = Pick<WegeSearch, 'land' | 'region' | 'gebiet' | 'grdmin' | 'grdmax' | 'q'>

function resolveFilterPath(
  search: WegeSearch,
  laender: Land[] | undefined,
  regionen: Region[] | undefined,
  gebiete: Gebiet[] | undefined,
): HierarchyPathSource {
  let landId = search.land
  let regionId = search.region
  const gebietId = search.gebiet

  const geb = gebietId !== undefined ? gebiete?.find((g) => g.ID === gebietId) : undefined
  if (geb?.REGION_ID && regionId === undefined) regionId = geb.REGION_ID
  if (geb?.LAND_ID && landId === undefined) landId = geb.LAND_ID

  const reg = regionId !== undefined ? regionen?.find((r) => r.ID === regionId) : undefined
  if (reg?.LAND_ID && landId === undefined) landId = reg.LAND_ID

  const land = landId !== undefined ? laender?.find((l) => l.ID === landId) : undefined

  return {
    landId,
    landName: land?.LAND ?? reg?.LAND ?? geb?.LAND,
    regionId,
    regionName: reg?.REGION ?? geb?.REGION,
    gebietId,
    gebietName: geb?.GEBIET,
    gruppeId: search.gruppe,
    gipfelId: search.gipfel,
  }
}

function WegeFilters({
  initial,
  viewMode,
  onlyMine,
  hasOwner,
  onApply,
  onToggleMine,
  onViewChange,
}: {
  initial: WegeFilter
  viewMode: WegeViewMode
  onlyMine: boolean
  hasOwner: boolean
  onApply: (filter: WegeFilter) => void
  onToggleMine: (next: boolean) => void
  onViewChange: (mode: WegeViewMode) => void
}) {
  const { t } = useI18n()
  const [filter, setFilter] = useState(initial)
  const laender = useLaender()
  const regionen = useRegionen()
  const gebiete = useGebiete()
  const grades = useGrades()

  const allRegionen = regionen.data ?? []
  const allGebiete = gebiete.data ?? []

  const visibleRegionen =
    filter.land !== undefined ? allRegionen.filter((r) => r.LAND_ID === filter.land) : allRegionen
  const visibleGebiete =
    filter.region !== undefined
      ? allGebiete.filter((g) => g.REGION_ID === filter.region)
      : filter.land !== undefined
        ? allGebiete.filter((g) => g.LAND_ID === filter.land)
        : allGebiete

  const gradeOptions = (grades.data ?? [])
    .filter((g) => g.GRDX > 0)
    .map((g) => ({ value: g.GRDX, label: g.GRDR ?? String(g.GRDX) }))

  const apply = () => onApply({ ...filter, q: filter.q?.trim() || undefined })

  const onLandChange = (land: number | undefined) => {
    setFilter((f) => {
      const keepRegion =
        land === undefined ||
        (f.region !== undefined && allRegionen.some((r) => r.ID === f.region && r.LAND_ID === land))
      const nextRegion = keepRegion ? f.region : undefined
      const keepGebiet =
        land === undefined ||
        (f.gebiet !== undefined &&
          allGebiete.some(
            (g) => g.ID === f.gebiet && g.LAND_ID === land && (nextRegion === undefined || g.REGION_ID === nextRegion),
          ))
      return { ...f, land, region: nextRegion, gebiet: keepGebiet ? f.gebiet : undefined }
    })
  }

  const onRegionChange = (region: number | undefined) => {
    setFilter((f) => {
      const keepGebiet =
        region === undefined ||
        (f.gebiet !== undefined && allGebiete.some((g) => g.ID === f.gebiet && g.REGION_ID === region))
      return { ...f, region, gebiet: keepGebiet ? f.gebiet : undefined }
    })
  }

  return (
    <FilterBar>
      <SelectField
        label={t('filter.land')}
        allLabel={t('filter.allLaender')}
        options={(laender.data ?? []).map((l) => ({ value: l.ID, label: l.LAND }))}
        value={filter.land}
        onChange={onLandChange}
      />
      <SelectField
        label={t('filter.region')}
        allLabel={t('filter.allRegions')}
        options={visibleRegionen.map((r) => ({ value: r.ID, label: r.REGION }))}
        value={filter.region}
        onChange={onRegionChange}
      />
      <SelectField
        label={t('filter.gebiet')}
        allLabel={t('filter.allGebiete')}
        options={visibleGebiete.map((g) => ({ value: g.ID, label: g.GEBIET }))}
        value={filter.gebiet}
        onChange={(gebiet) => setFilter((f) => ({ ...f, gebiet }))}
      />
      <SelectField
        label={t('filter.gradeFrom')}
        allLabel="–"
        options={gradeOptions}
        value={filter.grdmin}
        onChange={(grdmin) => setFilter((f) => ({ ...f, grdmin }))}
      />
      <SelectField
        label={t('filter.gradeTo')}
        allLabel="–"
        options={gradeOptions}
        value={filter.grdmax}
        onChange={(grdmax) => setFilter((f) => ({ ...f, grdmax }))}
      />
      <SearchField
        label={t('filter.search')}
        placeholder={t('wege.searchPlaceholder')}
        value={filter.q ?? ''}
        onChange={(q) => setFilter((f) => ({ ...f, q }))}
        onSubmit={apply}
      />
      <PrimaryButton onPress={apply}>{t('filter.apply')}</PrimaryButton>
      {hasOwner ? (
        <Checkbox className={styles.mineToggle} isSelected={onlyMine} onChange={onToggleMine}>
          <span className={styles.mineBox} aria-hidden="true">
            {onlyMine ? '✓' : null}
          </span>
          {t('filter.onlyMine')}
        </Checkbox>
      ) : null}
      <ToggleButtonGroup
        className={styles.viewSwitch}
        aria-label={t('wege.viewMode')}
        selectionMode="single"
        disallowEmptySelection
        selectedKeys={[viewMode]}
        onSelectionChange={(keys) => {
          const [next] = keys
          if (next === 'tree' || next === 'list' || next === 'map') onViewChange(next)
        }}
      >
        <ToggleButton id="tree" className={styles.viewButton}>
          {t('wege.viewTree')}
        </ToggleButton>
        <ToggleButton id="list" className={styles.viewButton}>
          {t('wege.viewList')}
        </ToggleButton>
        <ToggleButton id="map" className={styles.viewButton}>
          {t('wege.viewMap')}
        </ToggleButton>
      </ToggleButtonGroup>
    </FilterBar>
  )
}

function WegeList({
  filters,
  page,
  onPage,
  onOpenWeg,
}: {
  filters: WegeFilterParams
  page: number
  onPage: (p: number) => void
  onOpenWeg: (id: number) => void
}) {
  const { t } = useI18n()
  const wege = useWege({ page, page_size: PAGE_SIZE, ...filters })

  return (
    <QueryView query={wege}>
      {(data) => (
        <>
          <OrderedTable<WegListItem>
            position={(w) => ({ entity: 'wege', id: w.ID, parentId: w.GIPFEL_ID })}
            textValue={(w) => orDash(w.WEG)}
            label={t('wege.table')}
            rows={data.items}
            rowKey={(w) => w.ID}
            onRowClick={(w) => onOpenWeg(w.ID)}
            columns={[
              { header: t('col.land'), cell: (w) => orDash(w.LAND), className: 'text-dim' },
              { header: t('col.region'), cell: (w) => orDash(w.REGION), className: 'text-dim' },
              { header: t('col.gebiet'), cell: (w) => orDash(w.GEBIET), className: 'text-dim' },
              {
                header: t('col.gipfel'),
                cell: (w) => (
                  <>
                    {orDash(w.GIPFEL)}
                    {w.GRUPPE ? (
                      <>
                        <br />
                        <small className="text-dim">{w.GRUPPE}</small>
                      </>
                    ) : null}
                  </>
                ),
              },
              {
                header: t('col.weg'),
                cell: (w) => (
                  <>
                    <strong>{orDash(w.WEG)}</strong> <MslIndicator source={w} />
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
                  <span className={styles.quality} title={qualityLabel(w.QW, t)}>
                    {qualitySymbol(w.QW)}
                  </span>
                ),
                className: 'nowrap',
              },
              { header: t('col.charakter'), cell: (w) => <TagList list={w.CHARAKTER} /> },
              { header: t('col.sicherung'), cell: (w) => <TagList list={w.SICHERUNG} /> },
              { header: t('col.begehungenShort'), cell: (w) => w.N_BEGEHUNGEN },
            ]}
          />
          <Paginator total={data.total} page={data.page} pageSize={data.page_size} onPage={onPage} />
        </>
      )}
    </QueryView>
  )
}

export function WegeView() {
  const { t } = useI18n()
  const search = wegeRoute.useSearch()
  const navigate = useNavigate({ from: wegeRoute.fullPath })
  const owner = useOwner()
  const laender = useLaender()
  const regionen = useRegionen()
  const gebiete = useGebiete()
  const [creating, setCreating] = useState<CreationContext | null>(null)
  const [excludedCreated, setExcludedCreated] = useState<HierarchyNodeKey | null>(null)
  const [mapPickSession, setMapPickSession] = useState<MapPickSession | null>(null)
  const guard = useEditGuard()

  const viewMode: WegeViewMode = search.view ?? (search.page !== undefined ? 'list' : 'tree')
  const page = search.page ?? 1
  const onlyMine = search.mine === 1
  const hasOwner = Boolean(owner.data?.owner)
  const selected = parseNodeKey(search.sel)

  const filter: WegeFilter = {
    land: search.land,
    region: search.region,
    gebiet: search.gebiet,
    grdmin: search.grdmin,
    grdmax: search.grdmax,
    q: search.q,
  }
  const filterParams: WegeFilterParams = {
    land_id: search.land,
    region_id: search.region,
    gebiet_id: search.gebiet,
    gruppe_id: search.gruppe,
    gipfel_id: search.gipfel,
    grdx_min: search.grdmin,
    grdx_max: search.grdmax,
    search: search.q,
    only_mine: onlyMine ? true : undefined,
  }
  const mapFilterParams: GipfelMapParams = {
    land_id: search.land,
    region_id: search.region,
    gebiet_id: search.gebiet,
    gruppe_id: search.gruppe,
    grdmin: search.grdmin,
    grdmax: search.grdmax,
    search: search.q,
    only_mine: onlyMine ? true : undefined,
  }

  const filterPath = resolveFilterPath(search, laender.data, regionen.data, gebiete.data)
  const selectedPath = useSelectedHierarchyPath(selected)
  const activePath = selectedPath ?? filterPath
  const breadcrumbSegments = buildBreadcrumbSegments(t('hierarchy.root'), activePath)

  const autoExpandedKeys: HierarchyNodeKey[] = [
    ...new Set([
      ...ancestorExpandedKeys(filterPath),
      ...(selectedPath ? ancestorExpandedKeys(selectedPath, selected) : []),
    ]),
  ]

  const selectNodeKey = (key: HierarchyNodeKey) => {
    if (search.sel === key) return
    void navigate({ search: (prev) => ({ ...prev, sel: key }) })
  }

  const selectNode = (level: HierarchyLevel, id: number) => selectNodeKey(formatNodeKey(level, id))

  const closeDetail = () => {
    if (search.sel === undefined) return
    setMapPickSession(null)
    void navigate({ search: (prev) => ({ ...prev, sel: undefined }) })
  }

  const showOnMap = (target: ShowOnMapTarget) => {
    guard.requestDiscard(() => {
      setMapPickSession(null)
      void navigate({
        search: (prev) => ({
          ...prev,
          view: 'map',
          page: undefined,
          land: target.landId ?? undefined,
          region: target.level === 'land' ? undefined : (target.regionId ?? undefined),
          gebiet:
            target.level === 'land' || target.level === 'region'
              ? undefined
              : (target.gebietId ?? undefined),
          gruppe: target.level === 'gruppe' ? (target.gruppeId ?? undefined) : undefined,
          gipfel: undefined,
          sel:
            target.level === 'gipfel' && target.gipfelId != null
              ? formatNodeKey('gipfel', target.gipfelId)
              : undefined,
        }),
      })
    })
  }

  const createChild = (entity: HierarchyEntity) => {
    if (!selected || !selectedPath || entity === 'land') return
    if (entity === 'gipfel' && selected.level === 'gruppe') {
      if (selectedPath.gebietId == null) return
      guard.requestDiscard(() => setCreating({ entity, parentId: selectedPath.gebietId!, gruppeId: selected.id, parentName: selectedPath.gebietName ?? String(selectedPath.gebietId) }))
    } else {
      const parentName = selectedPath.landName && selected.level === 'land' ? selectedPath.landName
        : selected.level === 'region' ? selectedPath.regionName : selected.level === 'gebiet' ? selectedPath.gebietName : selectedPath.gipfelName
      guard.requestDiscard(() => setCreating({ entity, parentId: selected.id, parentName: parentName ?? String(selected.id) }))
    }
  }

  const deletedNode = () => {
    if (!selected || !selectedPath) { closeDetail(); return }
    const parent = selected.level === 'weg' ? { level: 'gipfel' as const, id: selectedPath.gipfelId }
      : selected.level === 'gipfel' ? selectedPath.gruppeId != null ? { level: 'gruppe' as const, id: selectedPath.gruppeId } : { level: 'gebiet' as const, id: selectedPath.gebietId }
        : selected.level === 'gruppe' ? { level: 'gebiet' as const, id: selectedPath.gebietId }
          : selected.level === 'gebiet' ? { level: 'region' as const, id: selectedPath.regionId }
            : selected.level === 'region' ? { level: 'land' as const, id: selectedPath.landId } : null
    const segment = parent?.id != null && parent.id > 0 ? { ...parent, id: parent.id, key: formatNodeKey(parent.level, parent.id), label: '', active: true }
      : { level: 'root' as const, label: '', active: true }
    void navigate({ replace: true, search: (previous) => searchAfterMove(searchForBreadcrumbClick(previous, segment), selectedPath) })
  }

  return (
    <>
      <WegeFilters
        key={JSON.stringify(filter)}
        initial={filter}
        viewMode={viewMode}
        onlyMine={onlyMine}
        hasOwner={hasOwner}
        onApply={(next) =>
          void navigate({
            search: (prev) => ({
              ...prev,
              ...next,
              gruppe: next.gebiet === prev.gebiet ? prev.gruppe : undefined,
              gipfel: next.gebiet === prev.gebiet ? prev.gipfel : undefined,
              page: undefined,
            }),
          })
        }
        onToggleMine={(next) =>
          void navigate({
            search: (prev) => ({ ...prev, mine: next ? 1 : undefined, page: undefined }),
          })
        }
        onViewChange={(mode) => {
          if (mode !== 'map') setMapPickSession(null)
          void navigate({
            search: (prev) => ({
              ...prev,
              view: mode === 'tree' ? undefined : mode,
              page: mode === 'list' ? prev.page : undefined,
            }),
          })
        }}
      />

      <HierarchyBreadcrumb
        segments={breadcrumbSegments}
        onSelect={(segment) => void navigate({ search: (prev) => searchForBreadcrumbClick(prev, segment) })}
      />

      <div className={editStyles.actions}>
        <Button type="button" className={editStyles.button} onPress={() => guard.requestDiscard(() => setCreating({ entity: 'land' }))}>{t('edit.addEntity', { entity: t('land.title') })}</Button>
        {excludedCreated === search.sel ? <output>{t('edit.savedExcluded')}</output> : null}
      </div>

      <div className={selected || creating ? `${styles.workspace} ${styles.workspaceSplit}` : styles.workspace}>
        <div className={styles.master}>
          {viewMode === 'tree' ? (
            <WegeTree
              key={JSON.stringify(filterParams)}
              filters={filterParams}
              autoExpandedKeys={autoExpandedKeys}
              selectedKey={search.sel}
              onSelectNode={selectNodeKey}
            />
          ) : viewMode === 'map' ? (
            <Suspense fallback={<div className="text-dim">{t('map.loading')}</div>}>
              <SummitMapView
                filters={mapFilterParams}
                hasOwner={hasOwner}
                selectedSummitId={selected?.level === 'gipfel' ? selected.id : undefined}
                onSelectSummit={(id) => selectNode('gipfel', id)}
                pickSession={mapPickSession}
              />
            </Suspense>
          ) : (
            <WegeList
              filters={filterParams}
              page={page}
              onPage={(p) =>
                void navigate({ search: (prev) => ({ ...prev, view: 'list', page: p === 1 ? undefined : p }) })
              }
              onOpenWeg={(id) => selectNode('weg', id)}
            />
          )}
        </div>

        {creating ? <HierarchyCreatePanel key={JSON.stringify(creating)} context={creating} filters={filterParams} onCancel={() => setCreating(null)} onCreated={(id, excluded) => {
          const key = formatNodeKey(creating.entity, id)
          setExcludedCreated(excluded ? key : null)
          setCreating(null)
          selectNodeKey(key)
        }} /> : selected ? (
          <HierarchyDetailPane
            selected={selected}
            onClose={closeDetail}
            onSelect={selectNode}
            mode="responsive"
            onCreateChild={selectedPath ? createChild : undefined}
            onMoved={(path) => { void navigate({ search: (previous) => searchAfterMove(previous, path) }) }}
            onDeleted={deletedNode}
            onShowOnMap={showOnMap}
            isMapView={viewMode === 'map'}
            onMapPickSessionChange={viewMode === 'map' ? setMapPickSession : undefined}
          />
        ) : null}
      </div>
    </>
  )
}
