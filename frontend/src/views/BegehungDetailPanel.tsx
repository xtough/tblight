import { useBegehungDetail } from '../api/queries.ts'
import type { SeilschaftMember } from '../api/types.ts'
import { Grade, Tag } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection, KeyValue } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash, personName } from '../domain/format.ts'

export function BegehungDetailPanel({ id, onClose }: { id: number; onClose: () => void }) {
  const query = useBegehungDetail(id)
  const b = query.data

  return (
    <DetailPanel
      isOpen
      onClose={onClose}
      title={b?.ID ? orDash(b.DATUM) : query.isPending ? 'Lade…' : 'Begehung'}
      subtitle={b?.ID ? `${orDash(b.WEG)} · ${orDash(b.GIPFEL)} · ${orDash(b.GEBIET)}` : undefined}
    >
      <QueryView query={query}>
        {(beg) =>
          !beg.ID ? (
            <Empty>Begehung nicht gefunden.</Empty>
          ) : (
            <>
              <DetailSection>
                <KeyValue
                  items={[
                    ['Grad', <Grade key="grad" grdx={beg.GRDX} text={beg.GRAD_TEXT} />],
                    ['Region', orDash(beg.REGION)],
                  ]}
                />
              </DetailSection>

              {beg.NOTIZ ? (
                <DetailSection title="Notiz">
                  <p>{beg.NOTIZ}</p>
                </DetailSection>
              ) : null}

              {beg.seilschaft.length ? (
                <DetailSection title="Seilschaft">
                  <DataTable<SeilschaftMember>
                    label="Seilschaft"
                    rows={beg.seilschaft}
                    rowKey={(s) => s.ID}
                    columns={[
                      {
                        header: 'Person',
                        cell: (s) => (
                          <>
                            {personName(s.VORNAME, s.NAME)} {s.SPITZNAME ? <small className="tag">{s.SPITZNAME}</small> : null}
                          </>
                        ),
                      },
                      { header: 'Art', cell: (s) => <Tag>{s.ART}</Tag> },
                      { header: 'Stil', cell: (s) => <Tag>{s.STIL}</Tag> },
                      { header: 'Grad', cell: (s) => (s.GRAD_BEG_TEXT ? <Grade grdx={s.GRDXBEG} text={s.GRAD_BEG_TEXT} /> : '–') },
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
