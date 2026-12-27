import { createContext, useContext, useState, type ReactNode } from 'react'
import type { BegehungDetail } from '../api/types.ts'
import { isExactDate, repeatTeam, type DraftPartner } from '../domain/ascent-edit.ts'

interface LastAscent { date: string; team: DraftPartner[] }
const AscentSession = createContext<{ last: LastAscent | null; remember: (record: BegehungDetail) => void }>({ last: null, remember: () => {} })

export function AscentSessionProvider({ children }: { children: ReactNode }) {
  const [last, setLast] = useState<LastAscent | null>(null)
  return <AscentSession value={{ last, remember: (record) => {
    if (record.DATUM && isExactDate(record.DATUM)) setLast({ date: record.DATUM, team: repeatTeam(record) })
  } }}>{children}</AscentSession>
}

export const useAscentSession = () => useContext(AscentSession)
