import { Link } from '@tanstack/react-router'
import { useGebiete, useGipfel } from '../api/queries.ts'
import type { GipfelListItem } from '../api/types.ts'
import { Tag } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { usePanelParam } from '../components/DetailPanel.tsx'
import { QueryView } from '../components/StateViews.tsx'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { gebietRoute } from '../router.tsx'
import { GipfelDetailPanel } from './GipfelDetailPanel.tsx'
import styles from './GebieteView.module.css'
import { WegDetailPanel } from './WegDetailPanel.tsx'

export function GipfelListView() {
  const { t } = useI18n()
  const { gebietId } = gebietRoute.useParams()
  const gebiete = useGebiete()
  const gipfel = useGipfel({ gebiet_id: gebietId, page_size: 200 })
  const gipfelPanel = usePanelParam('gipfel')
  const wegPanel = usePanelParam('weg')
  const gebiet = gebiete.data?.find((g) => g.ID === gebietId)

  return (
    <>
      <nav className={styles.breadcrumb} aria-label={t('gipfelList.breadcrumb')}>
        <Link to="/gebiete">{t('gipfelList.root')}</Link> <span className={styles.sep}>›</span>
        <strong>{gebiet?.GEBIET ?? '…'}</strong>
      </nav>

      <QueryView query={gipfel}>
        {(data) => (
          <DataTable<GipfelListItem>
            label={t('gipfelList.table')}
            rows={data.items}
            rowKey={(g) => g.ID}
            onRowClick={(g) => gipfelPanel.open(g.ID)}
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
              { header: t('col.routen'), cell: (g) => g.N_WEGE },
              { header: t('col.begehungen'), cell: (g) => g.N_BEGEHUNGEN },
            ]}
          />
        )}
      </QueryView>

      {wegPanel.id !== undefined ? (
        <WegDetailPanel id={wegPanel.id} onClose={wegPanel.close} />
      ) : gipfelPanel.id !== undefined ? (
        <GipfelDetailPanel id={gipfelPanel.id} onClose={gipfelPanel.close} onOpenWeg={wegPanel.open} />
      ) : null}
    </>
  )
}
