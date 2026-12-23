import { describe, expect, it } from 'vitest'

describe('toolchain', () => {
  it('runs tests in a DOM environment', () => {
    document.body.innerHTML = '<p>ok</p>'
    expect(document.querySelector('p')).toHaveTextContent('ok')
  })
})
