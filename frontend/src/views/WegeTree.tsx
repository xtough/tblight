import { useQueries, useQuery, type UseQueryResult } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Button, Tree, TreeItem, TreeItemContent, type Key, type Selection } from 'react-aria-components'
import { queries } from '../api/queries.ts'
import type {
  WegeFilterParams,
  WegeTreeGipfelItem,
  WegeTreeLevel,
  WegeTreeResponse,
  WegeTreeWegItem,
} from '../api/types.ts'
import { MslIndicator, RouteGrade, TagList } from '../components/Badges.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash, qualityLabel, qualitySymbol } from '../domain/format.ts'
import { formatNodeKey, parseNodeKey, type HierarchyNodeKey } from '../domain/search.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import styles from './WegeTree.module.css'
import { DragHandle, useOrdering } from '../components/Ordering.tsx'
import { positionedHierarchyItem, type PositionedItem } from '../domain/reordering.ts'

interface ChildQuerySpec {
  level: Exclude<WegeTreeLevel, 'land'>
  parent_id: number
}

const CHILD_LEVEL_FOR_PREFIX: Record<string, ChildQuerySpec['level']> = {
  land: 'region',
  region: 'gebiet',
  gebiet: 'gebiet_children',
  gruppe: 'gruppe_gipfel',
  gipfel: 'wege',
}

function toChildQuerySpec(key: string): ChildQuerySpec | null {
  const parsed = parseNodeKey(key)
  if (!parsed) return null
  const level = CHILD_LEVEL_FOR_PREFIX[parsed.level]
  if (!level) return null
  return { level, parent_id: parsed.id }
}

type ResultMap = Map<string, UseQueryResult<WegeTreeResponse>>

function renderBranchState(
  nodeKey: string,
  result: UseQueryResult<WegeTreeResponse> | undefined,
  t: I18n['t'],
): ReactNode | null {
  if (!result || result.isPending) {
    return (
      <TreeItem id={`${nodeKey}:loading`} textValue={t('state.loading')} isDisabled className={styles.item}>
        <TreeItemContent>
          <div className={styles.row}>
            <span className="text-dim">{t('state.loading')}</span>
          </div>
        </TreeItemContent>
      </TreeItem>
    )
  }
  if (result.isError) {
    return (
      <TreeItem
        id={`${nodeKey}:error`}
        textValue={t('state.retry')}
        onAction={() => void result.refetch()}
        className={styles.item}
      >
        <TreeItemContent>
          <div className={`${styles.row} ${styles.errorRow}`}>
            <span>{t('state.loadFailed', { reason: result.error.message })}</span>
            <Button className={styles.retryBtn} onPress={() => void result.refetch()}>
              {t('state.retry')}
            </Button>
          </div>
        </TreeItemContent>
      </TreeItem>
    )
  }
  return null
}

function renderWegItem(weg: WegeTreeWegItem, t: I18n['t']): ReactNode {
  const name = orDash(weg.WEG)
  const qLabel = qualityLabel(weg.QW, t)
  const key = formatNodeKey('weg', weg.ID)
  return (
    <TreeItem key={key} id={key} textValue={name} className={styles.item}>
      <TreeItemContent>
        <div className={`${styles.row} ${styles.wegRow}`}>
          <DragHandle name={name} />
          <span className={styles.wegName}>{name}</span>
          <RouteGrade grdx={weg.GRDX} text={weg.GRAD_TEXT} grdspText={weg.GRDSP_TEXT} grdo={weg.GRDO} />
          <MslIndicator source={weg} />
          <span className={styles.quality} title={qLabel} aria-label={`${t('col.quality')}: ${qLabel}`}>
            {qualitySymbol(weg.QW)}
          </span>
          {weg.CHARAKTER || weg.SICHERUNG ? (
            <span className={styles.tags}>
              <TagList list={weg.CHARAKTER} />
              <TagList list={weg.SICHERUNG} />
            </span>
          ) : null}
          <span className={styles.ascents}>
            {t('col.begehungenShort')}: {weg.N_BEGEHUNGEN}
          </span>
        </div>
      </TreeItemContent>
    </TreeItem>
  )
}

function renderGipfelItem(
  gipfel: WegeTreeGipfelItem,
  expandedKeys: Set<Key>,
  results: ResultMap,
  toggleKey: (key: string) => void,
  i18n: I18n,
): ReactNode {
  const nodeKey = formatNodeKey('gipfel', gipfel.ID)
  const isExpanded = expandedKeys.has(nodeKey)
  const result = isExpanded ? results.get(nodeKey) : undefined
  const stateNode = isExpanded ? renderBranchState(nodeKey, result, i18n.t) : null
  const wege = result?.data?.level === 'wege' ? result.data.items : []

  return (
    <TreeItem
      key={nodeKey}
      id={nodeKey}
      textValue={gipfel.GIPFEL}
      hasChildItems
      onAction={() => toggleKey(nodeKey)}
      className={styles.item}
    >
      <TreeItemContent>
        <div className={styles.row}>
          <DragHandle name={gipfel.GIPFEL} />
          <Button slot="chevron" className={styles.chevron}>
            ▸
          </Button>
          <span className={styles.branchName}>{gipfel.GIPFEL}</span>
          {gipfel.NAME2 ? <small className="text-dim">{gipfel.NAME2}</small> : null}
          <span className={styles.count}>{i18n.tn('count.wege', gipfel.N_WEGE)}</span>
        </div>
      </TreeItemContent>
      {stateNode}
      {isExpanded && !stateNode ? wege.map((w) => renderWegItem(w, i18n.t)) : null}
    </TreeItem>
  )
}

export function WegeTree({
  filters,
  autoExpandedKeys,
  selectedKey,
  onSelectNode,
}: {
  filters: WegeFilterParams
  autoExpandedKeys: HierarchyNodeKey[]
  selectedKey: HierarchyNodeKey | undefined
  onSelectNode: (key: HierarchyNodeKey) => void
}) {
  const i18n = useI18n()
  const [userOverrides, setUserOverrides] = useState<Map<string, boolean>>(() => new Map())

  const expandedKeys = new Set<Key>()
  for (const k of autoExpandedKeys) {
    if (userOverrides.get(k) !== false) expandedKeys.add(k)
  }
  for (const [k, isOpen] of userOverrides) {
    if (isOpen) expandedKeys.add(k)
  }

  const rootQuery = useQuery(queries.wegeTree({ ...filters, level: 'land' }))

  const expandedSpecs = [...expandedKeys]
    .map((k) => {
      const key = String(k)
      const spec = toChildQuerySpec(key)
      return spec ? { key, spec } : null
    })
    .filter((entry): entry is { key: string; spec: ChildQuerySpec } => entry !== null)

  const childQueries = useQueries({
    queries: expandedSpecs.map(({ spec }) => queries.wegeTree({ ...filters, ...spec })),
  })

  const results: ResultMap = new Map()
  expandedSpecs.forEach(({ key }, idx) => {
    const res = childQueries[idx]
    if (res) results.set(key, res)
  })

  const positions = new Map<Key, PositionedItem>()
  const names = new Map<Key, string>()
  const groupAreas = new Map<number, number>()
  for (const [parentKey, result] of results) {
    const parent = parseNodeKey(parentKey)
    if (parent && result.data?.level === 'gebiet_children') {
      for (const group of result.data.gruppen) groupAreas.set(group.ID, parent.id)
    }
  }
  for (const [parentKey, result] of results) {
    const parent = parseNodeKey(parentKey)
    const data = result.data
    if (!parent || !data) continue
    const children = data.level === 'region' ? data.items.map((row) => ({ key: formatNodeKey('region', row.ID), name: row.REGION }))
      : data.level === 'gebiet' ? data.items.map((row) => ({ key: formatNodeKey('gebiet', row.ID), name: row.GEBIET }))
        : data.level === 'gebiet_children' ? data.gipfel.map((row) => ({ key: formatNodeKey('gipfel', row.ID), name: row.GIPFEL }))
          : data.level === 'gruppe_gipfel' ? data.items.map((row) => ({ key: formatNodeKey('gipfel', row.ID), name: row.GIPFEL }))
            : data.level === 'wege' ? data.items.map((row) => ({ key: formatNodeKey('weg', row.ID), name: orDash(row.WEG) })) : []
    for (const child of children) {
      const item = positionedHierarchyItem(child.key, parent, groupAreas.get(parent.id))
      if (item) { positions.set(child.key, item); names.set(child.key, child.name) }
    }
  }
  const ordering = useOrdering(positions, (key) => names.get(key) ?? String(key))

  const handleExpandedChange = (next: Set<Key>) => {
    setUserOverrides((prev) => {
      const updated = new Map(prev)
      for (const k of next) {
        const s = String(k)
        if (!expandedKeys.has(s)) updated.set(s, true)
      }
      for (const k of expandedKeys) {
        const s = String(k)
        if (!next.has(s)) updated.set(s, false)
      }
      return updated
    })
  }

  const toggleKey = (key: string) => {
    const next = new Set(expandedKeys)
    if (next.has(key)) next.delete(key)
    else next.add(key)
    handleExpandedChange(next)
  }

  const handleSelectionChange = (selection: Selection) => {
    if (selection === 'all') return
    const [first] = selection
    if (first === undefined) return
    const parsed = parseNodeKey(String(first))
    if (parsed) onSelectNode(formatNodeKey(parsed.level, parsed.id))
  }

  return (
    <QueryView query={rootQuery}>
      {(root) => {
        const laender = root.level === 'land' ? root.items : []
        if (!laender.length) return <Empty>{i18n.t('wege.empty')}</Empty>

        return (
          <div className={styles.wrap}>
            {ordering.feedback}
            <Tree
              aria-label={i18n.t('wege.tree')}
              className={styles.tree}
              selectionMode="single"
              selectionBehavior="replace"
              selectedKeys={selectedKey ? [selectedKey] : []}
              onSelectionChange={handleSelectionChange}
              expandedKeys={expandedKeys}
              onExpandedChange={handleExpandedChange}
              dragAndDropHooks={ordering.dragAndDropHooks}
            >
              {laender.map((land) => {
                const landKey = formatNodeKey('land', land.ID)
                const landExpanded = expandedKeys.has(landKey)
                const landRes = landExpanded ? results.get(landKey) : undefined
                const landState = landExpanded ? renderBranchState(landKey, landRes, i18n.t) : null
                const regionen = landRes?.data?.level === 'region' ? landRes.data.items : []

                return (
                  <TreeItem
                    key={landKey}
                    id={landKey}
                    textValue={land.LAND}
                    hasChildItems
                    onAction={() => toggleKey(landKey)}
                    className={styles.item}
                  >
                    <TreeItemContent>
                      <div className={styles.row}>
                        {/* React Aria requires a drag slot on every row; countries have no position. */}
                        <Button slot="drag" isDisabled aria-hidden="true" style={{ display: 'none' }} />
                        <Button slot="chevron" className={styles.chevron}>
                          ▸
                        </Button>
                        <span className={styles.branchName}>{land.LAND}</span>
                        <span className={styles.count}>{i18n.tn('count.wege', land.N_WEGE)}</span>
                      </div>
                    </TreeItemContent>
                    {landState}
                    {landExpanded && !landState
                      ? regionen.map((reg) => {
                          const regKey = formatNodeKey('region', reg.ID)
                          const regExpanded = expandedKeys.has(regKey)
                          const regRes = regExpanded ? results.get(regKey) : undefined
                          const regState = regExpanded ? renderBranchState(regKey, regRes, i18n.t) : null
                          const gebiete = regRes?.data?.level === 'gebiet' ? regRes.data.items : []

                          return (
                            <TreeItem
                              key={regKey}
                              id={regKey}
                              textValue={reg.REGION}
                              hasChildItems
                              onAction={() => toggleKey(regKey)}
                              className={styles.item}
                            >
                              <TreeItemContent>
                                <div className={styles.row}>
                                  <DragHandle name={reg.REGION} disabled={ordering.pending} />
                                  <Button slot="chevron" className={styles.chevron}>
                                    ▸
                                  </Button>
                                  <span className={styles.branchName}>{reg.REGION}</span>
                                  <span className={styles.count}>{i18n.tn('count.wege', reg.N_WEGE)}</span>
                                </div>
                              </TreeItemContent>
                              {regState}
                              {regExpanded && !regState
                                ? gebiete.map((geb) => {
                                    const gebKey = formatNodeKey('gebiet', geb.ID)
                                    const gebExpanded = expandedKeys.has(gebKey)
                                    const gebRes = gebExpanded ? results.get(gebKey) : undefined
                                    const gebState = gebExpanded ? renderBranchState(gebKey, gebRes, i18n.t) : null
                                    const gruppen =
                                      gebRes?.data?.level === 'gebiet_children' ? gebRes.data.gruppen : []
                                    const ungrouped =
                                      gebRes?.data?.level === 'gebiet_children' ? gebRes.data.gipfel : []

                                    return (
                                      <TreeItem
                                        key={gebKey}
                                        id={gebKey}
                                        textValue={geb.GEBIET}
                                        hasChildItems
                                        onAction={() => toggleKey(gebKey)}
                                        className={styles.item}
                                      >
                                        <TreeItemContent>
                                          <div className={styles.row}>
                                            <DragHandle name={geb.GEBIET} disabled={ordering.pending} />
                                            <Button slot="chevron" className={styles.chevron}>
                                              ▸
                                            </Button>
                                            <span className={styles.branchName}>{geb.GEBIET}</span>
                                            <span className={styles.count}>{i18n.tn('count.wege', geb.N_WEGE)}</span>
                                          </div>
                                        </TreeItemContent>
                                        {gebState}
                                        {gebExpanded && !gebState ? (
                                          <>
                                            {gruppen.map((grp) => {
                                              const grpKey = formatNodeKey('gruppe', grp.ID)
                                              const grpExpanded = expandedKeys.has(grpKey)
                                              const grpRes = grpExpanded ? results.get(grpKey) : undefined
                                              const grpState = grpExpanded
                                                ? renderBranchState(grpKey, grpRes, i18n.t)
                                                : null
                                              const grpSummits =
                                                grpRes?.data?.level === 'gruppe_gipfel' ? grpRes.data.items : []

                                              return (
                                                <TreeItem
                                                  key={grpKey}
                                                  id={grpKey}
                                                  textValue={grp.GRUPPE}
                                                  hasChildItems
                                                  onAction={() => toggleKey(grpKey)}
                                                  className={styles.item}
                                                >
                                                  <TreeItemContent>
                                                    <div className={styles.row}>
                                                      <Button slot="drag" isDisabled aria-hidden="true" style={{ display: 'none' }} />
                                                      <Button slot="chevron" className={styles.chevron}>
                                                        ▸
                                                      </Button>
                                                      <span className={styles.branchName}>{grp.GRUPPE}</span>
                                                      <span className={styles.count}>
                                                        {i18n.tn('count.gipfel', grp.N_GIPFEL)} ·{' '}
                                                        {i18n.tn('count.wege', grp.N_WEGE)}
                                                      </span>
                                                    </div>
                                                  </TreeItemContent>
                                                  {grpState}
                                                  {grpExpanded && !grpState
                                                    ? grpSummits.map((gp) =>
                                                        renderGipfelItem(gp, expandedKeys, results, toggleKey, i18n),
                                                      )
                                                    : null}
                                                </TreeItem>
                                              )
                                            })}
                                            {ungrouped.map((gp) =>
                                              renderGipfelItem(gp, expandedKeys, results, toggleKey, i18n),
                                            )}
                                          </>
                                        ) : null}
                                      </TreeItem>
                                    )
                                  })
                                : null}
                            </TreeItem>
                          )
                        })
                      : null}
                  </TreeItem>
                )
              })}
            </Tree>
          </div>
        )
      }}
    </QueryView>
  )
}
