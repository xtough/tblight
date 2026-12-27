import { useDeleteHierarchy } from '../api/queries.ts'
import type { HierarchyEntity } from '../api/types.ts'
import { DeleteControl } from '../components/EditControls.tsx'

export function HierarchyDeleteAction({ entity, id, name, onDeleted }: { entity: HierarchyEntity; id: number; name: string; onDeleted: () => void }) {
  const remove = useDeleteHierarchy()
  return <DeleteControl name={name} onDelete={(force) => remove.mutateAsync({ entity, id, force })} onDeleted={onDeleted} />
}
