import { describe, expect, it } from 'vitest'
import { ApiError } from './client.ts'
import { dependencyWarning, mutationErrorDetail } from './mutation-errors.ts'

describe('mutation error details', () => {
  it('preserves positive counts and protected dependency status', () => {
    expect(dependencyWarning(new ApiError(409, { dependents: { WEGE: 2, GIPFEL: 1, empty: 0, invalid: '3' }, blocked: true, message: 'Protected' })))
      .toEqual({ counts: { WEGE: 2, GIPFEL: 1 }, blocked: true, message: 'Protected' })
    expect(dependencyWarning(new ApiError(409, { dependents: { WEGE: 2 } }))?.blocked).toBe(false)
  })

  it.each([new Error('Network'), new ApiError(422, 'Invalid'), new ApiError(409, {}), new ApiError(409, { dependents: { WEGE: 0 } })])('does not invent dependencies for %s', (error) => {
    expect(dependencyWarning(error)).toBeNull()
  })

  it('extracts backend and validation messages without replacing their text', () => {
    expect(mutationErrorDetail(new ApiError(422, [{ msg: 'Invalid date' }, { msg: 'Unknown parent' }]))).toBe('Invalid date; Unknown parent')
    expect(mutationErrorDetail(new ApiError(409, { message: 'Protected' }))).toBe('Protected')
    expect(mutationErrorDetail(new Error('Network'))).toBe('Network')
    expect(mutationErrorDetail(new ApiError(503, {}))).toBeNull()
    expect(mutationErrorDetail(null)).toBeNull()
  })
})
