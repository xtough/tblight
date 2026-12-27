import { Button, DropIndicator, useDragAndDrop, type Key } from 'react-aria-components'
import { useState } from 'react'
import { useReorderEntity } from '../api/queries.ts'
import { relativeReorderRequest, type PositionedItem, type RelativeDrop } from '../domain/reordering.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { EditorError } from './EditControls.tsx'
import { useEditorGuard } from './EditorGuard.tsx'
import styles from './Ordering.module.css'

function scopeType(item: PositionedItem): string {
  const scope = item.entity === 'begehungen' ? item.datum : `${item.parentId}-${item.entity === 'gipfel' ? item.gruppeId ?? 'none' : ''}`
  return `application/x-tblight-${item.entity}-${scope}`
}

export function useOrdering(items: ReadonlyMap<Key, PositionedItem>, label: (key: Key) => string) {
  const { t } = useI18n()
  const mutation = useReorderEntity()
  const [feedback, setFeedback] = useState<string | null>(null)
  useEditorGuard(false, mutation.isPending)
  const { dragAndDropHooks } = useDragAndDrop({
    pointerDragSource: 'handle',
    isDisabled: mutation.isPending,
    getAllowedDropOperations: () => ['move'],
    getItems: (keys) => [...keys].flatMap((key) => {
      const item = items.get(key)
      return item ? [{ [scopeType(item)]: String(key), [`application/x-tblight-item-${item.entity}-${item.id}`]: String(key), 'text/plain': label(key) }] : []
    }),
    getDropOperation: (target, types) => {
      const item = target.type === 'item' ? items.get(target.key) : undefined
      return item && target.type === 'item' && target.dropPosition !== 'on' && types.has(scopeType(item)) && !types.has(`application/x-tblight-item-${item.entity}-${item.id}`) ? 'move' : 'cancel'
    },
    onReorder: (event) => {
      const request = relativeReorderRequest(event as RelativeDrop, items)
      if (!request) { setFeedback(t('order.invalid')); return }
      setFeedback(t('order.saving'))
      mutation.mutate(request, { onSuccess: () => setFeedback(t('order.saved')), onError: () => setFeedback(null) })
    },
    renderDropIndicator: (target) => <DropIndicator target={target} className={styles.drop} />,
  })
  return { dragAndDropHooks, pending: mutation.isPending, feedback: <><EditorError error={mutation.error} />{feedback ? <output className={styles.feedback}>{feedback}</output> : null}</> }
}

export function DragHandle({ name, disabled = false }: { name: string; disabled?: boolean }) {
  const { t } = useI18n()
  return <Button slot="drag" type="button" className={styles.handle} aria-label={t('order.move', { name })} isDisabled={disabled}>⠿</Button>
}
