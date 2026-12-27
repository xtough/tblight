import { useGipfelDetail } from '../api/queries.ts'
import type { GipfelWeg } from '../api/types.ts'
import { RouteGrade } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection, type DetailPanelMode } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash, qualityLabel, qualitySymbol } from '../domain/format.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

interface Props {
  id: number
  onClose: () => void
  onOpenWeg: (wegId: number) => void
  mode?: DetailPanelMode
}

export function GipfelDetailPanel({ id, onClose, onOpenWeg, mode = 'modal' }: Props) {
  const { t } = useI18n()
  const query = useGipfelDetail(id)
  const g = query.data

  const locationParts = [g?.GRUPPE, g?.GEBIET, g?.REGION].filter((part): part is string => Boolean(part))

  return (
    <DetailPanel
      isOpen
      mode={mode}
      onClose={onClose}
      title={g?.GIPFEL ?? (query.isPending ? t('state.loading') : t('gipfel.title'))}
      subtitle={
        g?.ID ? (
          <>
            {locationParts.length ? locationParts.join(' · ') : `${orDash(g.GEBIET)} · ${orDash(g.REGION)}`}
            {g.H ? <div>{t('gipfel.height', { height: g.H })}</div> : null}
          </>
        ) : undefined
      }
    >
      <QueryView query={query}>
        {(gipfel) =>
          !gipfel.ID ? (
            <Empty>{t('gipfel.notFound')}</Empty>
          ) : (
            <>
              <DetailSection title={t('gipfel.routes', { count: gipfel.wege.length })}>
                <DataTable<GipfelWeg>
                  label={t('gipfel.routesTable')}
                  rows={gipfel.wege}
                  rowKey={(w) => w.ID}
                  onRowClick={(w) => onOpenWeg(w.ID)}
                  columns={[
                    { header: t('col.weg'), cell: (w) => w.WEG },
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
        }
      </QueryView>
    </DetailPanel>
  )
}
