import { createClient } from 'openapi-typekit-fetch'
import type { paths } from './schema.generated.ts'

export type QueryValue = string | number | boolean | null | undefined

export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(`API request failed with status ${status}`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export const API_BASE = '/api'

function resolveBaseUrl(): string {
  if (
    typeof window !== 'undefined' &&
    window.location?.origin &&
    window.location.origin !== 'null'
  ) {
    return window.location.origin
  }
  return 'http://localhost'
}

export const apiClient = createClient<paths>({
  baseUrl: resolveBaseUrl(),
  headers: { Accept: 'application/json' },
  fetch: (request) => globalThis.fetch(request),
})

export function cleanQuery<T extends Record<string, unknown>>(params?: T): T {
  const cleaned: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value === undefined || value === null || value === '') continue
    cleaned[key] = value
  }
  return cleaned as T
}

function extractDetail(error: unknown): unknown {
  if (error !== null && typeof error === 'object' && 'detail' in error) {
    return (error as { detail?: unknown }).detail
  }
  return error
}

export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || !result.response.ok) {
    throw new ApiError(result.response.status, extractDetail(result.error))
  }
  return result.data as T
}

export function buildUrl(path: string, params?: object): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {}) as [string, QueryValue][]) {
    if (value === undefined || value === null || value === '') continue
    search.set(key, String(value))
  }
  const query = search.toString()
  return `${API_BASE}${path}${query ? `?${query}` : ''}`
}

async function readDetail(response: Response): Promise<unknown> {
  const text = await response.text()
  try {
    return (JSON.parse(text) as { detail?: unknown }).detail ?? text
  } catch {
    return text
  }
}

function parseFilename(contentDisposition: string | null): string | null {
  if (!contentDisposition) return null
  const quoted = /filename="([^"]+)"/i.exec(contentDisposition)
  if (quoted?.[1]) return quoted[1]
  const bare = /filename=([^;\s]+)/i.exec(contentDisposition)
  return bare?.[1] ?? null
}

export async function getBlob(
  path: string,
  params?: object,
  signal?: AbortSignal,
): Promise<{ blob: Blob; filename: string | null }> {
  const response = await fetch(buildUrl(path, params), { signal })
  if (!response.ok) throw new ApiError(response.status, await readDetail(response))
  return {
    blob: await response.blob(),
    filename: parseFilename(response.headers.get('Content-Disposition')),
  }
}

export async function postBinaryJson<T>(
  path: string,
  body: BodyInit,
  contentType = 'application/octet-stream',
  signal?: AbortSignal,
  params?: object,
): Promise<T> {
  const response = await fetch(buildUrl(path, params), {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': contentType,
    },
    body,
    signal,
  })
  if (!response.ok) throw new ApiError(response.status, await readDetail(response))
  return (await response.json()) as T
}
