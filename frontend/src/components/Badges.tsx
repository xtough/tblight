import { formatRouteGradeText, gradeLabel, originalGradeSuffix, qualitySymbol, splitTags } from '../domain/format.ts'

export function Rating({ value, hint }: { value: number | null | undefined; hint?: string | null }) {
  return value == null ? null : <span title={hint ?? undefined}>{qualitySymbol(value)}</span>
}

export function Grade({ grdx, text }: { grdx: number | null | undefined; text: string | null | undefined }) {
  const label = gradeLabel(grdx, text)
  return label === null ? <>–</> : <span className="grade">{label}</span>
}

export function RouteGrade({
  grdx,
  text,
  grdspText,
  grdo,
}: {
  grdx?: number | null
  text?: string | null
  grdspText?: string | null
  grdo?: string | null
}) {
  const primary = formatRouteGradeText({ grdx, gradText: text, grdspText })
  const orig = originalGradeSuffix(grdo, primary)
  if (!primary && !orig) return <>–</>
  if (!primary && orig) return <span className="grade">{orig}</span>
  return (
    <span>
      <span className="grade">{primary}</span>
      {orig ? <span className="text-dim"> [{orig}]</span> : null}
    </span>
  )
}

export function Tag({ children }: { children: string | null | undefined }) {
  return <span className="tag">{children?.trim() ? children : '–'}</span>
}

/** Comma-separated tag list (GROUP_CONCAT) rendered as tags; renders nothing when empty. */
export function TagList({ list }: { list: string | null | undefined }) {
  return (
    <>
      {splitTags(list).map((tag) => (
        <span key={tag} className="tag">
          {tag}
        </span>
      ))}
    </>
  )
}
