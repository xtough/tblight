import { useNavigate } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { useWegDetail } from '../api/queries.ts'
import type { WegBegehung, WegDetail } from '../api/types.ts'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection, KeyValue } from '../components/DetailPanel.tsx'
import { Grade, Tag } from '../components/Badges.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash, qualityLabel } from '../domain/format.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'

function ratingItems(weg: WegDetail, t: I18n['t']): [string, ReactNode][] {
  const items: [string, ReactNode][] = [['Grad', <Grade key="grad" grdx={weg.GRDX} text={weg.GRAD_TEXT} />]]
  if (weg.GRAD_OU_TEXT) items.push(['Onsight', <Grade key="ou" grdx={weg.GRDXOU} text={weg.GRAD_OU_TEXT} />])
  if (weg.GRAD_RP_TEXT) items.push(['Rotpunkt', <Grade key="rp" grdx={weg.GRDXRP} text={weg.GRAD_RP_TEXT} />])
  items.push(['Qualität', qualityLabel(weg.QW, t)])
  return items
}

export function WegDetailPanel({ id, onClose }: { id: number; onClose: () => void }) {
  const { t } = useI18n()
  const query = useWegDetail(id)
  const navigate = useNavigate()
  const w = query.data

  return (
    <DetailPanel
      isOpen
      onClose={onClose}
      title={w?.WEG ?? (query.isPending ? 'Lade…' : 'Weg')}
      subtitle={w?.ID ? `${orDash(w.GIPFEL)} · ${orDash(w.GEBIET)} · ${orDash(w.REGION)}` : undefined}
    >
      <QueryView query={query}>
        {(weg) =>
          !weg.ID ? (
            <Empty>Weg nicht gefunden.</Empty>
          ) : (
            <>
              <DetailSection title="Bewertung">
                <KeyValue items={ratingItems(weg, t)} />
              </DetailSection>

              <DetailSection title="Charakter">
                <div>
                  {weg.charakter.length ? weg.charakter.map((c) => <Tag key={c.CHARAKTER}>{c.CHARAKTER}</Tag>) : '–'}
                </div>
                <div style={{ marginTop: '.5rem' }}>
                  {weg.sicherung.map((s) => (
                    <Tag key={`s-${s.SIART}`}>{s.SIART}</Tag>
                  ))}
                  {weg.anforderung.map((a) => (
                    <Tag key={`a-${a.ANFORDERUNG}`}>{a.ANFORDERUNG}</Tag>
                  ))}
                  {weg.neigung.map((n) => (
                    <Tag key={`n-${n.NEIGUNG}`}>{n.NEIGUNG}</Tag>
                  ))}
                </div>
              </DetailSection>

              {weg.BESCHREIBUNG ? (
                <DetailSection title="Beschreibung">
                  <p>{weg.BESCHREIBUNG}</p>
                </DetailSection>
              ) : null}
              {weg.CRUX ? (
                <DetailSection title="Crux">
                  <p>{weg.CRUX}</p>
                </DetailSection>
              ) : null}
              {weg.TIPP ? (
                <DetailSection title="Tipp">
                  <p>{weg.TIPP}</p>
                </DetailSection>
              ) : null}

              {weg.begehungen.length ? (
                <DetailSection title={`Begehungen (${weg.begehungen.length})`}>
                  <DataTable<WegBegehung>
                    label="Begehungen des Weges"
                    rows={weg.begehungen}
                    rowKey={(b) => b.ID}
                    rowClassName={(b) => (b.EIGENE ? undefined : 'foreign')}
                    onRowClick={(b) => void navigate({ to: '/begehungen', search: { beg: b.ID } })}
                    columns={[
                      {
                        header: 'Datum',
                        cell: (b) => (
                          <>
                            {orDash(b.DATUM)}
                            {b.EIGENE ? null : <Tag>fremd</Tag>}
                          </>
                        ),
                        className: 'nowrap',
                      },
                      { header: 'Partner', cell: (b) => orDash(b.PARTNER) },
                      { header: 'Stil', cell: (b) => <Tag>{b.STIL}</Tag> },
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
