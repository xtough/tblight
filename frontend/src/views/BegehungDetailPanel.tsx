import { useBegehungDetail, useDeleteBegehung } from '../api/queries.ts'
import type { BegehungDetail, SeilschaftMember } from '../api/types.ts'
import { useState, type ReactNode } from 'react'
import { Button } from 'react-aria-components'
import { AscentEditor } from './AscentEditor.tsx'
import { DeleteControl } from '../components/EditControls.tsx'
import { isExactDate } from '../domain/ascent-edit.ts'
import editStyles from '../components/EditControls.module.css'
import { Grade, MslIndicator, Tag } from '../components/Badges.tsx'
import { ALPINE_ROUTE_TYPE } from '../domain/multipitch.ts'
import { OrderedTable } from '../components/OrderedTable.tsx'
import { DetailPanel, DetailSection, KeyValue } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatAscentDate, formatCount, orDash, personName } from '../domain/format.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

export function BegehungDetailPanel({ id, onClose, onSaved, onDeleted }: { id: number; onClose: () => void; onSaved?: (record: BegehungDetail, previous: BegehungDetail) => void; onDeleted?: () => void }) {
  const { t, locale } = useI18n()
  const query = useBegehungDetail(id)
  const b = query.data
  const [editing, setEditing] = useState<BegehungDetail | null>(null)
  const remove = useDeleteBegehung()

  return (
    <DetailPanel
      isOpen
      mode={editing ? 'responsive' : 'modal'}
      editing={editing !== null}
      actions={editing || !b?.ID ? undefined : <div className={editStyles.actions}>
        <Button type="button" className={editStyles.button} isDisabled={!isExactDate(b.DATUM)} onPress={() => setEditing(b)}>{t('edit.edit')}</Button>
        <DeleteControl name={`${b.DATUM ?? b.DU_TEXT ?? ''} · ${b.WEG ?? ''}`} onDelete={(force) => remove.mutateAsync({ id, force })} onDeleted={onDeleted ?? onClose} />
      </div>}
      onClose={onClose}
      title={b?.ID ? formatAscentDate(b.DATUM, b.DU, b.DU_TEXT, t('begehung.uncertainDate')) : query.isPending ? t('state.loading') : t('begehung.title')}
      subtitle={b?.ID ? `${orDash(b.WEG)} · ${orDash(b.GIPFEL)} · ${orDash(b.GEBIET)}` : undefined}
    >
      {editing ? <AscentEditor initial={editing} onCancel={() => setEditing(null)} onSaved={(record) => { const previous = editing; setEditing(null); onSaved?.(record, previous) }} /> : <QueryView query={query}>
        {(beg) =>
          !beg.ID ? (
            <Empty>{t('begehung.notFound')}</Empty>
          ) : (
            <>
              {!isExactDate(beg.DATUM) ? <p>{t('edit.historicalReadOnly')}</p> : null}
              <DetailSection>
                <KeyValue
                  items={[
                    [t('col.grad'), <Grade key="grad" grdx={beg.GRDX} text={beg.GRAD_TEXT} />],
                    ...(beg.TYP === ALPINE_ROUTE_TYPE || (beg.MSL_COUNT ?? 0) > 0
                      ? [[t('msl.sectionTitle'), <MslIndicator key="msl" source={beg} />] as [string, ReactNode]]
                      : []),
                    [t('filter.region'), orDash(beg.REGION)],
                    ...((beg.GEZ ?? 0) > 0 ? [[t('begehung.routeNumber'), formatCount(beg.GEZ!, locale)] as [string, ReactNode]] : []),
                    ...(beg.OWNER_BEG_NR != null ? [[t('begehung.ownerNumber'), formatCount(beg.OWNER_BEG_NR, locale)] as [string, ReactNode]] : []),
                    ...(beg.OWNER_VORSTIEG_NR != null ? [[t('begehung.ownerLeads'), formatCount(beg.OWNER_VORSTIEG_NR, locale)] as [string, ReactNode]] : []),
                  ]}
                />
              </DetailSection>

              {beg.NOTIZ ? (
                <DetailSection title={t('detail.note')}>
                  <p>{beg.NOTIZ}</p>
                </DetailSection>
              ) : null}

              {beg.seilschaft.length ? (
                <DetailSection title={t('begehung.team')}>
                  <OrderedTable<SeilschaftMember>
                    position={(s) => ({ entity: 'seilschaft', id: s.ID, parentId: id })}
                    textValue={(s) => personName(s.VORNAME, s.NAME)}
                    label={t('begehung.team')}
                    rows={beg.seilschaft}
                    rowKey={(s) => s.ID}
                    columns={[
                      {
                        header: t('col.person'),
                        cell: (s) => (
                          <>
                            {personName(s.VORNAME, s.NAME)} {s.SPITZNAME ? <small className="tag">{s.SPITZNAME}</small> : null}
                          </>
                        ),
                      },
                      { header: t('col.art'), cell: (s) => <Tag>{s.ART}</Tag> },
                      { header: t('col.stil'), cell: (s) => <Tag>{s.STIL}</Tag> },
                      { header: t('col.grad'), cell: (s) => (s.GRAD_BEG_TEXT ? <Grade grdx={s.GRDXBEG} text={s.GRAD_BEG_TEXT} /> : '–') },
                      ...(beg.seilschaft.some((s) => s.NOTIZ?.trim()) ? [{ header: t('detail.note'), cell: (s: SeilschaftMember) => s.NOTIZ?.trim() ? s.NOTIZ : '–' }] : []),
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
