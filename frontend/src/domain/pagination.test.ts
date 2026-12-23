import { describe, expect, it } from 'vitest'
import { clampPage, pageCount, pageWindow } from './pagination.ts'

describe('pageCount', () => {
  it('rounds up partial pages', () => {
    expect(pageCount(101, 50)).toBe(3)
    expect(pageCount(100, 50)).toBe(2)
  })
  it('is at least one page', () => {
    expect(pageCount(0, 50)).toBe(1)
    expect(pageCount(-3, 50)).toBe(1)
    expect(pageCount(10, 0)).toBe(1)
    expect(pageCount(Number.NaN, 50)).toBe(1)
  })
})

describe('clampPage', () => {
  it('keeps pages within range', () => {
    expect(clampPage(0, 5)).toBe(1)
    expect(clampPage(9, 5)).toBe(5)
    expect(clampPage(3.7, 5)).toBe(3)
    expect(clampPage(Number.NaN, 5)).toBe(1)
    expect(clampPage(2, 0)).toBe(1)
  })
})

describe('pageWindow', () => {
  it('shows two pages on each side', () => {
    expect(pageWindow(5, 10)).toEqual([3, 4, 5, 6, 7])
  })
  it('is cut at the start and end', () => {
    expect(pageWindow(1, 10)).toEqual([1, 2, 3])
    expect(pageWindow(10, 10)).toEqual([8, 9, 10])
  })
  it('handles a single page and out-of-range input', () => {
    expect(pageWindow(1, 1)).toEqual([1])
    expect(pageWindow(42, 3)).toEqual([1, 2, 3])
  })
})
