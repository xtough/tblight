import { useNavigate } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { useWegDetail } from '../api/queries.ts'
import type { WegBegehung, WegDetail } from '../api/types.ts'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection, KeyValue, type DetailPanelMode } from '../components/DetailPanel.tsx'
import { Grade, Tag } from '../components/Badges.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash, qualityLabel } from '../domain/format.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'

function ratingItems(weg: WegDetail, t: I18n['t']): [string, ReactNode][] {
  const items: [string, ReactNode][] = [[t('col.grad'), <Grade key="grad" grdx={weg.GRDX} text={weg.GRAD_TEXT} />]]
  if (weg.GRAD_OU_TEXT) {
    items.push([t('weg.withoutSupport'), <Grade key="ou" grdx={weg.GRDXOU} text={weg.GRAD_OU_TEXT} />])
  }
  if (weg.GRAD_RP_TEXT) {
    items.push([t('weg.redpoint'), <Grade key="rp" grdx={weg.GRDXRP} text={weg.GRAD_RP_TEXT} />])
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
  return items
}

export function WegDetailPanel({
  id,
  onClose,
  mode = 'modal',
}: {
  id: number
  onClose: () => void
  mode?: DetailPanelMode
}) {
  const { t } = useI18n()
  const query = useWegDetail(id)
  const navigate = useNavigate()
  const w = query.data
  const subtitleParts = [w?.GIPFEL, w?.GRUPPE, w?.GEBIET, w?.REGION].filter((part): part is string => Boolean(part))

  return (
    <DetailPanel
      isOpen
      mode={mode}
      onClose={onClose}
      title={w?.WEG ?? (query.isPending ? t('state.loading') : t('weg.title'))}
      subtitle={w?.ID ? (subtitleParts.length ? subtitleParts.join(' · ') : `${orDash(w.GIPFEL)} · ${orDash(w.GEBIET)} · ${orDash(w.REGION)}`) : undefined}
    >
      <QueryView query={query}>
        {(weg) =>
          !weg.ID ? (
            <Empty>{t('weg.notFound')}</Empty>
          ) : (
            <>
              <DetailSection title={t('weg.rating')}>
                <KeyValue items={ratingItems(weg, t)} />
              </DetailSection>

              <DetailSection title={t('col.charakter')}>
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
                <DetailSection title={t('weg.description')}>
                  <p>{weg.BESCHREIBUNG}</p>
                </DetailSection>
              ) : null}
              {weg.CRUX ? (
                <DetailSection title={t('weg.crux')}>
                  <p>{weg.CRUX}</p>
                </DetailSection>
              ) : null}
              {weg.TIPP ? (
                <DetailSection title={t('weg.tip')}>
                  <p>{weg.TIPP}</p>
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
        }
      </QueryView>
    </DetailPanel>
  )
}
