import type { ReactNode } from 'react'
import {
  Button,
  Input,
  Label,
  ListBox,
  ListBoxItem,
  Popover,
  SearchField as AriaSearchField,
  Select,
  SelectValue,
} from 'react-aria-components'
import styles from './FilterBar.module.css'

export function FilterBar({ children }: { children: ReactNode }) {
  return <div className={styles.filters}>{children}</div>
}

const ALL = '__all__'

export interface Option {
  value: number
  label: string
}

interface SelectFieldProps {
  label: string
  options: Option[]
  value: number | undefined
  onChange: (value: number | undefined) => void
  /** Label of the "no filter" entry, e.g. "Alle Regionen". */
  allLabel: string
}

export function SelectField({ label, options, value, onChange, allLabel }: SelectFieldProps) {
  const items = [{ id: ALL, label: allLabel }, ...options.map((o) => ({ id: String(o.value), label: o.label }))]
  const selected = value === undefined ? ALL : String(value)

  return (
    <Select
      className={styles.field}
      selectedKey={selected}
      onSelectionChange={(key) => onChange(key === ALL || key === null ? undefined : Number(key))}
    >
      <Label className={styles.label}>{label}</Label>
      <Button className={styles.select}>
        <SelectValue />
        <span aria-hidden="true">▾</span>
      </Button>
      <Popover className={styles.popover}>
        <ListBox className={styles.listbox} items={items}>
          {(item) => (
            <ListBoxItem id={item.id} className={styles.option} textValue={item.label}>
              {item.label}
            </ListBoxItem>
          )}
        </ListBox>
      </Popover>
    </Select>
  )
}

interface SearchFieldProps {
  label: string
  value: string
  onChange: (value: string) => void
  onSubmit?: () => void
  placeholder?: string
}

export function SearchField({ label, value, onChange, onSubmit, placeholder }: SearchFieldProps) {
  return (
    <AriaSearchField className={styles.field} value={value} onChange={onChange} onSubmit={onSubmit}>
      <Label className={styles.label}>{label}</Label>
      <Input className={styles.input} placeholder={placeholder} />
    </AriaSearchField>
  )
}

export function PrimaryButton({ children, onPress }: { children: ReactNode; onPress: () => void }) {
  return (
    <Button className={styles.primary} onPress={onPress}>
      {children}
    </Button>
  )
}
