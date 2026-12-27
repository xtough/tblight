export function optionalText(value: string): string | null {
  return value.trim() || null
}

export function optionalNumber(value: string, integer = false): number | null {
  if (value.trim() === '') return null
  const number = Number(value)
  if (!Number.isFinite(number) || (integer && !Number.isSafeInteger(number))) throw new RangeError('invalidNumber')
  return number
}

export function textInput(value: string | number | null | undefined): string {
  return value == null ? '' : String(value)
}

export function flagInput(value: string | null | undefined): boolean {
  return value === 'T'
}

export function flagValue(checked: boolean): 'F' | 'T' {
  return checked ? 'T' : 'F'
}

export function recurringDateInput(value: number | null | undefined): { day: string; month: string } {
  if (value == null || !Number.isInteger(value) || value < 1 || value > 365) return { day: '', month: '' }
  const date = new Date(Date.UTC(2001, 0, value))
  return { day: String(date.getUTCDate()), month: String(date.getUTCMonth() + 1) }
}

export function recurringDayNumber(day: string, month: string): number | null {
  if (day === '' && month === '') return null
  const d = optionalNumber(day, true)
  const m = optionalNumber(month, true)
  if (d == null || m == null || d < 1 || d > 31 || m < 1 || m > 12) throw new RangeError('invalidRecurringDate')
  const date = new Date(Date.UTC(2001, m - 1, d))
  if (date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) throw new RangeError('invalidRecurringDate')
  return Math.round((date.getTime() - Date.UTC(2001, 0, 1)) / 86400000) + 1
}
