import { useBegehungDetail } from '../api/queries.ts'
import type { SeilschaftMember } from '../api/types.ts'
import { Grade, Tag } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection, KeyValue } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash, personName } from '../domain/format.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

export function BegehungDetailPanel({ id, onClose }: { id: number; onClose: () => void }) {
  const { t } = useI18n()
  const query = useBegehungDetail(id)
  const b = query.data

  return (
    <DetailPanel
      isOpen
      onClose={onClose}
      title={b?.ID ? orDash(b.DATUM) : query.isPending ? t('state.loading') : t('begehung.title')}
      subtitle={b?.ID ? `${orDash(b.WEG)} · ${orDash(b.GIPFEL)} · ${orDash(b.GEBIET)}` : undefined}
    >
      <QueryView query={query}>
        {(beg) =>
          !beg.ID ? (
            <Empty>{t('begehung.notFound')}</Empty>
          ) : (
            <>
              <DetailSection>
                <KeyValue
                  items={[
                    [t('col.grad'), <Grade key="grad" grdx={beg.GRDX} text={beg.GRAD_TEXT} />],
                    [t('filter.region'), orDash(beg.REGION)],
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
                  <DataTable<SeilschaftMember>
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
                    ]}
                  />
                </DetailSection>
              ) : null}
            </>
          )
        }
      </QueryView>
    </DetailPanel>
  )
}
