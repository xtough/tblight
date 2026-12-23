export function pageCount(total: number, pageSize: number): number {
  if (!Number.isFinite(total) || total <= 0 || pageSize <= 0) return 1
  return Math.ceil(total / pageSize)
}

export function clampPage(page: number, pages: number): number {
  if (!Number.isFinite(page)) return 1
  return Math.min(Math.max(1, Math.trunc(page)), Math.max(1, pages))
}

/** Page numbers shown around the current page (legacy UI: two on each side). */
export function pageWindow(page: number, pages: number, radius = 2): number[] {
  const current = clampPage(page, pages)
  const first = Math.max(1, current - radius)
  const last = Math.min(pages, current + radius)
  const result: number[] = []
  for (let p = first; p <= last; p++) result.push(p)
  return result
}
