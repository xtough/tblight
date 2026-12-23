import { gradeLabel, splitTags } from '../domain/format.ts'

export function Grade({ grdx, text }: { grdx: number | null | undefined; text: string | null | undefined }) {
  const label = gradeLabel(grdx, text)
  return label === null ? <>–</> : <span className="grade">{label}</span>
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
