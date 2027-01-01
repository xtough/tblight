import { DropIndicator, Tree, TreeItem, TreeItemContent, useDragAndDrop, type Key } from 'react-aria-components'
import { useState, type ReactNode } from 'react'
import { moveRelative } from '../domain/reordering.ts'
import { DragHandle } from './Ordering.tsx'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './Ordering.module.css'

export function OrderedDraftList<T>({ items, itemKey, textValue, label, disabled, onChange, children }: {
  items: readonly T[]; itemKey: (item: T) => Key; textValue: (item: T) => string; label: string; disabled: boolean;
  onChange: (items: T[]) => void; children: (item: T) => ReactNode
}) {
  const { t } = useI18n()
  const [feedback, setFeedback] = useState<'order.draft' | 'order.invalid' | null>(null)
  const { dragAndDropHooks } = useDragAndDrop({
    pointerDragSource: 'handle', isDisabled: disabled,
    getAllowedDropOperations: () => ['move'],
    getItems: (keys) => [...keys].map((key) => ({ 'application/x-tblight-draft': String(key), [`application/x-tblight-draft-${key}`]: String(key), 'text/plain': textValue(items.find((item) => itemKey(item) === key)!) })),
    getDropOperation: (target, types) => target.type === 'item' && target.dropPosition !== 'on' && types.has('application/x-tblight-draft') && !types.has(`application/x-tblight-draft-${target.key}`) ? 'move' : 'cancel',
    onReorder: (event) => {
      const keys = [...event.keys]
      const next = keys.length === 1 && event.target.dropPosition !== 'on' ? moveRelative(items, itemKey, keys[0]!, event.target.key, event.target.dropPosition) : null
      if (next) { onChange(next); setFeedback('order.draft') } else setFeedback('order.invalid')
    },
    renderDropIndicator: (target) => <DropIndicator target={target} className={styles.drop} />,
  })
  return <>{feedback ? <output>{t(feedback)}</output> : null}<Tree aria-label={label} selectionMode="none" keyboardNavigationBehavior="tab" dragAndDropHooks={dragAndDropHooks}>
    {items.map((item) => <TreeItem key={itemKey(item)} id={itemKey(item)} textValue={textValue(item)}><TreeItemContent><DragHandle name={textValue(item)} disabled={disabled} />{children(item)}</TreeItemContent></TreeItem>)}
  </Tree></>
}
