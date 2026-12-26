import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
import { YearHeatmap } from './YearHeatmap.tsx'

describe('YearHeatmap', () => {
  it('renders active days as clickable accessible buttons and calls onSelectDay', async () => {
    const onSelectDay = vi.fn<(y: number, m: number, d: number) => void>()
    const user = userEvent.setup()

    render(
      <LocaleProvider initialLang="en">
        <YearHeatmap
          year={2024}
          days={[
            {
              DATUM: '2024-05-17',
              YEAR: 2024,
              MONTH: 5,
              DAY: 17,
              N_TOTAL: 5,
              N_LEAD: 3,
              N_FOLLOW: 1,
              N_ATTEMPTS: 1,
              N_OTHER: 0,
              N_NOTIZEN: 1,
            },
          ]}
          onSelectDay={onSelectDay}
        />
      </LocaleProvider>,
    )

    expect(screen.getByRole('region', { name: 'Activity calendar for 2024' })).toBeInTheDocument()
    const activeBtn = screen.getByRole('button', { name: /5 ascents \(3 L · 1 F · 1 Att\.\)/ })
    expect(activeBtn).toHaveAttribute('data-date', '2024-05-17')
    expect(activeBtn).toHaveAttribute('data-level', '4')

    await user.click(activeBtn)
    expect(onSelectDay).toHaveBeenCalledWith(2024, 5, 17)
  })
})
