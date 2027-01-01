import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { test } from 'node:test'

const dist = new URL('../.vitepress/dist/', import.meta.url)
const site = 'https://xtough.github.io/tblight/'
const sitemap = readFileSync(new URL('sitemap.xml', dist), 'utf8')
const locations = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((match) => match[1])
const locationSet = new Set(locations)
const alternates = [...sitemap.matchAll(/<xhtml:link\b[^>]*\bhref="([^"]+)"/g)].map((match) => match[1])

test('sitemap URLs and language alternates stay within the GitHub Pages site', () => {
  assert.ok(locations.length > 0, 'Sitemap must contain page URLs')
  assert.ok(alternates.length > 0, 'Sitemap must contain language alternates')
  for (const value of [...locations, ...alternates]) {
    const url = new URL(value)
    assert.equal(url.origin, 'https://xtough.github.io')
    assert.ok(url.pathname.startsWith('/tblight/'), `Wrong base path: ${value}`)
    assert.equal(url.search, '')
    assert.equal(url.hash, '')
  }
})

test('sitemap lists every published page exactly once, using clean URLs', () => {
  const expected = readdirSync(dist, { recursive: true })
    .map((file) => file.replaceAll('\\', '/'))
    .filter((file) => file.endsWith('.html') && file !== '404.html')
    .map((file) => site + file.replace(/(^|\/)index\.html$/, '$1').replace(/\.html$/, ''))
  assert.deepEqual([...locations].sort(), expected.sort())
  assert.ok(locationSet.has(site), 'English home page must be included')
  assert.ok(locationSet.has(site + 'de/'), 'German home page must be included')
})

test('language alternates refer to pages listed in the sitemap', () => {
  for (const alternate of alternates) {
    assert.ok(locationSet.has(alternate), `Unknown language alternate: ${alternate}`)
  }
})
