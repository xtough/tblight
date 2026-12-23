import { useGipfelDetail } from '../api/queries.ts'
import type { GipfelWeg } from '../api/types.ts'
import { Grade } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { DetailPanel, DetailSection } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash } from '../domain/format.ts'

interface Props {
  id: number
  onClose: () => void
  onOpenWeg: (wegId: number) => void
}

export function GipfelDetailPanel({ id, onClose, onOpenWeg }: Props) {
  const query = useGipfelDetail(id)
  const g = query.data

  return (
    <DetailPanel
      isOpen
      onClose={onClose}
      title={g?.GIPFEL ?? (query.isPending ? 'Lade…' : 'Gipfel')}
      subtitle={
        g?.ID ? (
          <>
            {orDash(g.GEBIET)} · {orDash(g.REGION)}
            {g.H ? <div>{g.H} m Höhe</div> : null}
          </>
        ) : undefined
      }
    >
      <QueryView query={query}>
        {(gipfel) =>
          !gipfel.ID ? (
            <Empty>Gipfel nicht gefunden.</Empty>
          ) : (
            <>
              <DetailSection title={`Routen (${gipfel.wege.length})`}>
                <DataTable<GipfelWeg>
                  label="Routen des Gipfels"
                  rows={gipfel.wege}
                  rowKey={(w) => w.ID}
                  onRowClick={(w) => onOpenWeg(w.ID)}
                  columns={[
                    { header: 'Weg', cell: (w) => w.WEG },
                    { header: 'Grad', cell: (w) => <Grade grdx={w.GRDX} text={w.GRAD_TEXT} /> },
                    { header: 'Begeh.', cell: (w) => w.N_BEGEHUNGEN },
                  ]}
                />
              </DetailSection>
              {gipfel.NOTIZ ? (
                <DetailSection title="Notiz">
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
