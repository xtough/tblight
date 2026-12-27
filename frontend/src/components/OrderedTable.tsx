import { Button, Cell, Column as AriaColumn, Row, Table, TableBody, TableHeader, type Key } from 'react-aria-components'
import type { PositionedItem } from '../domain/reordering.ts'
import type { Column } from './DataTable.tsx'
import { DragHandle, useOrdering } from './Ordering.tsx'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './DataTable.module.css'

/** Opt-in ordering for sibling tables; unrelated native DataTable users stay unchanged. */
export function OrderedTable<T>({ rows, columns, rowKey, rowClassName, onRowClick, label, position, textValue }: {
  rows: T[]; columns: Column<T>[]; rowKey: (row: T) => Key; rowClassName?: (row: T) => string | undefined;
  onRowClick?: (row: T) => void; label: string; position: (row: T) => PositionedItem | null; textValue: (row: T) => string
}) {
  const { t } = useI18n()
  const positions = new Map<Key, PositionedItem>()
  const labels = new Map<Key, string>()
  for (const row of rows) {
    const key = rowKey(row)
    const item = position(row)
    if (item) positions.set(key, item)
    labels.set(key, textValue(row))
  }
  const ordering = useOrdering(positions, (key) => labels.get(key) ?? String(key))
  return <>{ordering.feedback}<div className={styles.wrap}>
    <Table className={styles.table} aria-label={label} dragAndDropHooks={ordering.dragAndDropHooks} selectionMode="none">
      <TableHeader>
        <AriaColumn id="order" isRowHeader>{t('order.heading')}</AriaColumn>
        {columns.map((column) => <AriaColumn id={column.header} key={column.header}>{column.header}</AriaColumn>)}
      </TableHeader>
      <TableBody items={rows}>
        {(row) => <Row id={rowKey(row)} textValue={textValue(row)} onAction={onRowClick ? () => onRowClick(row) : undefined} className={[onRowClick ? styles.clickable : undefined, rowClassName?.(row)].filter(Boolean).join(' ')}>
          <Cell>{positions.has(rowKey(row)) ? <DragHandle name={textValue(row)} disabled={ordering.pending} /> : <Button slot="drag" isDisabled aria-hidden="true" style={{ display: 'none' }} />}</Cell>
          {columns.map((column) => <Cell key={column.header} className={column.className}>{column.cell(row)}</Cell>)}
        </Row>}
      </TableBody>
    </Table>
  </div></>
}
