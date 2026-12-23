import type { KeyboardEvent, ReactNode } from 'react'
import styles from './DataTable.module.css'

export interface Column<T> {
  header: string
  cell: (row: T) => ReactNode
  className?: string
}

interface DataTableProps<T> {
  rows: T[]
  columns: Column<T>[]
  rowKey: (row: T) => string | number
  rowClassName?: (row: T) => string | undefined
  onRowClick?: (row: T) => void
  label: string
}

export function DataTable<T>({ rows, columns, rowKey, rowClassName, onRowClick, label }: DataTableProps<T>) {
  const activate = (row: T) => onRowClick?.(row)
  const onKeyDown = (event: KeyboardEvent, row: T) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      activate(row)
    }
  }

  return (
    <div className={styles.wrap}>
      <table className={styles.table} aria-label={label}>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.header} scope="col">
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              className={[onRowClick ? styles.clickable : undefined, rowClassName?.(row)].filter(Boolean).join(' ') || undefined}
              tabIndex={onRowClick ? 0 : undefined}
              onClick={onRowClick ? () => activate(row) : undefined}
              onKeyDown={onRowClick ? (event) => onKeyDown(event, row) : undefined}
            >
              {columns.map((col) => (
                <td key={col.header} className={col.className}>
                  {col.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
