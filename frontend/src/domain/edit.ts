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
