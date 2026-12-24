import { useGipfelDetail } from '../api/queries.ts'
import type { GipfelWeg } from '../api/types.ts'
import { Grade } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash } from '../domain/format.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

interface Props {
  id: number
  onClose: () => void
  onOpenWeg: (wegId: number) => void
}

export function GipfelDetailPanel({ id, onClose, onOpenWeg }: Props) {
  const { t } = useI18n()
  const query = useGipfelDetail(id)
  const g = query.data

  return (
    <DetailPanel
      isOpen
      onClose={onClose}
      title={g?.GIPFEL ?? (query.isPending ? t('state.loading') : t('gipfel.title'))}
      subtitle={
        g?.ID ? (
          <>
            {orDash(g.GEBIET)} · {orDash(g.REGION)}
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
                    { header: t('col.grad'), cell: (w) => <Grade grdx={w.GRDX} text={w.GRAD_TEXT} /> },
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
