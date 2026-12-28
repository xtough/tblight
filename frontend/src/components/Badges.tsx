import type { MslSummarySource } from '../api/types.ts'
import { formatRouteGradeText, gradeLabel, originalGradeSuffix, qualitySymbol, splitTags } from '../domain/format.ts'
import { describeMslIndicator } from '../domain/multipitch.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'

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

export function MslIndicator({ source }: { source: MslSummarySource }) {
  const { t } = useI18n()
  const model = describeMslIndicator(source, {
    pitchesShort: t('msl.pitchesShort'),
    alpineShort: t('msl.alpineShort'),
    presenceShort: t('msl.presenceShort'),
    conflictShort: (count) => t('msl.conflictShort', { count }),
  })
  if (!model) return null
  return (
    <>
      {model.alpine ? <span className="tag">{t('msl.alpineShort')}</span> : null}
      {model.summary ? <span className="tag">{model.summary}</span> : null}
      {model.conflict ? (
        <span className="tag" data-msl-conflict="true">
          {model.conflict}
        </span>
      ) : null}
    </>
  )
}
