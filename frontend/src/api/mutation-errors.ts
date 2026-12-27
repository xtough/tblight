import { ApiError } from './client.ts'

export interface DependencyWarning {
  counts: Record<string, number>
  blocked: boolean
  message: string | null
}

export function dependencyWarning(error: unknown): DependencyWarning | null {
  if (!(error instanceof ApiError) || error.status !== 409 || !error.detail || typeof error.detail !== 'object') return null
  const detail = error.detail
  if (!('dependents' in detail) || !detail.dependents || typeof detail.dependents !== 'object') return null
  const counts: Record<string, number> = {}
  for (const [table, count] of Object.entries(detail.dependents)) {
    if (typeof count === 'number' && Number.isInteger(count) && count > 0) counts[table] = count
  }
  if (!Object.keys(counts).length) return null
  return {
    counts,
    blocked: 'blocked' in detail && detail.blocked === true,
    message: 'message' in detail && typeof detail.message === 'string' ? detail.message : null,
  }
}

export function mutationErrorDetail(error: unknown): string | null {
  if (error instanceof ApiError) {
    if (typeof error.detail === 'string') return error.detail
    if (error.detail && typeof error.detail === 'object' && 'message' in error.detail && typeof error.detail.message === 'string') return error.detail.message
    if (Array.isArray(error.detail)) {
      const messages = error.detail.flatMap((item: unknown) => item && typeof item === 'object' && 'msg' in item && typeof item.msg === 'string' ? [item.msg] : [])
      return messages.length ? messages.join('; ') : null
    }
    return null
  }
  return error instanceof Error ? error.message : null
}
