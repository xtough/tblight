import { describe, expect, it } from 'vitest'
import { buildYearHeatmap, heatmapIntensityLevel } from './heatmap.ts'

describe('heatmap domain helper', () => {
  it('scales intensity levels cleanly for both low-volume and high-volume years', () => {
    expect(heatmapIntensityLevel(0, 10)).toBe(0)
    expect(heatmapIntensityLevel(1, 1)).toBe(1)
    expect(heatmapIntensityLevel(2, 3)).toBe(2)
    expect(heatmapIntensityLevel(4, 4)).toBe(4)
    expect(heatmapIntensityLevel(1, 12)).toBe(1)
    expect(heatmapIntensityLevel(6, 12)).toBe(2)
    expect(heatmapIntensityLevel(9, 12)).toBe(3)
    expect(heatmapIntensityLevel(12, 12)).toBe(4)
  })

  it('builds a Monday-first calendar grid with 366 days for leap year 2024', () => {
    const grid = buildYearHeatmap(2024, [
      { DATUM: '2024-01-01', YEAR: 2024, MONTH: 1, DAY: 1, N_TOTAL: 2, N_LEAD: 2, N_FOLLOW: 0, N_ATTEMPTS: 0, N_OTHER: 0, N_NOTIZEN: 0 },
      { DATUM: '2024-02-29', YEAR: 2024, MONTH: 2, DAY: 29, N_TOTAL: 8, N_LEAD: 6, N_FOLLOW: 1, N_ATTEMPTS: 1, N_OTHER: 0, N_NOTIZEN: 1 },
    ])
    // 2024-01-01 was a Monday -> 0 leading padding cells
    expect(grid.weeks[0]?.[0]?.date).toBe('2024-01-01')
    expect(grid.weeks[0]?.[0]?.count).toBe(2)
    expect(grid.weeks[0]?.[0]?.level).toBe(1)

    const allDates = grid.weeks.flat().filter((c) => c.date !== null)
    expect(allDates).toHaveLength(366)
    const leap = allDates.find((c) => c.date === '2024-02-29')
    expect(leap?.count).toBe(8)
    expect(leap?.level).toBe(4)
    expect(grid.monthLabels).toHaveLength(12)
    expect(grid.weeks.every((w) => w.length === 7)).toBe(true)
  })

  it('pads leading days when Jan 1 is not a Monday (2025-01-01 was Wednesday)', () => {
    const grid = buildYearHeatmap(2025, [])
    // Mon (0), Tue (1) padded, Wed (2) = 2025-01-01
    expect(grid.weeks[0]?.[0]?.date).toBeNull()
    expect(grid.weeks[0]?.[1]?.date).toBeNull()
    expect(grid.weeks[0]?.[2]?.date).toBe('2025-01-01')
    const allDates = grid.weeks.flat().filter((c) => c.date !== null)
    expect(allDates).toHaveLength(365)
  })
})
