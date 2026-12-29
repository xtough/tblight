import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const repoRoot = path.resolve(__dirname, '..', '..')
const docsRoot = path.join(repoRoot, 'docs')

const IGNORED_DIRS = new Set([
  '.agents',
  '.git',
  '.github',
  '.playwright-mcp',
  '.venv',
  '__pycache__',
  'node_modules',
  'openspec',
  'release_build',
  'starter_build',
  'tb',
  'tb_repro',
  'temp',
  '.vitepress',
])

const IGNORED_FILES = new Set([
  'CHANGELOG.md',
  'CLAUDE.md',
])

function collectMarkdownFiles(dir) {
  const results = []
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (IGNORED_DIRS.has(entry.name)) continue
      results.push(...collectMarkdownFiles(path.join(dir, entry.name)))
    } else if (entry.isFile() && entry.name.endsWith('.md')) {
      const rel = path.relative(repoRoot, path.join(dir, entry.name))
      if (IGNORED_FILES.has(rel)) continue
      results.push(path.join(dir, entry.name))
    }
  }
  return results
}

function stripAngleBrackets(text) {
  let out = ''
  let depth = 0
  for (const ch of text) {
    if (ch === '<') depth += 1
    else if (ch === '>' && depth > 0) depth -= 1
    else if (depth === 0) out += ch
  }
  return out
}

function slugifyHeading(text) {
  return stripAngleBrackets(text)
    .trim()
    .toLowerCase()
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/[^\p{L}\p{N}\s-]/gu, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
}

function extractHeadingSlugs(content) {
  const slugs = new Set()
  const counts = new Map()
  let inFence = false
  for (const line of content.split(/\r?\n/)) {
    if (/^\s*```/.test(line)) {
      inFence = !inFence
      continue
    }
    if (inFence) continue
    const match = /^#{1,6}\s+(.+?)\s*#*\s*$/.exec(line)
    if (!match) continue
    const base = slugifyHeading(match[1])
    if (!base) continue
    const seen = counts.get(base) ?? 0
    counts.set(base, seen + 1)
    slugs.add(seen === 0 ? base : `${base}-${seen}`)
  }
  return slugs
}

function extractLinks(content) {
  const links = []
  const lines = content.split(/\r?\n/)
  let inFence = false
  let inFrontmatter = false
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    if (i === 0 && line.trim() === '---') {
      inFrontmatter = true
      continue
    }
    if (inFrontmatter) {
      if (line.trim() === '---') inFrontmatter = false
      continue
    }
    if (/^\s*```/.test(line)) {
      inFence = !inFence
      continue
    }
    if (inFence) continue

    // Strip inline code spans before scanning for links
    const cleaned = line.replace(/`[^`]*`/g, '')
    const re = /!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g
    let m
    while ((m = re.exec(cleaned)) !== null) {
      links.push({ target: m[1], line: i + 1 })
    }
  }
  return links
}

function resolveVitePressRoute(routePath) {
  const stripped = routePath.replace(/^\/+/, '').replace(/\/+$/, '')
  const candidates = []
  if (stripped === '') {
    candidates.push(path.join(docsRoot, 'en', 'index.md'))
  } else if (stripped === 'de') {
    candidates.push(path.join(docsRoot, 'de', 'index.md'))
  } else if (stripped.startsWith('de/')) {
    const sub = stripped.slice(3)
    candidates.push(path.join(docsRoot, 'de', `${sub}.md`))
    candidates.push(path.join(docsRoot, 'de', sub, 'index.md'))
    candidates.push(path.join(docsRoot, stripped))
  } else {
    candidates.push(path.join(docsRoot, 'en', `${stripped}.md`))
    candidates.push(path.join(docsRoot, 'en', stripped, 'index.md'))
    candidates.push(path.join(docsRoot, stripped))
  }
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return candidate
  }
  return null
}

const files = collectMarkdownFiles(repoRoot)
const slugCache = new Map()

function getSlugs(filePath) {
  if (!slugCache.has(filePath)) {
    slugCache.set(filePath, extractHeadingSlugs(fs.readFileSync(filePath, 'utf8')))
  }
  return slugCache.get(filePath)
}

const errors = []

for (const file of files) {
  const content = fs.readFileSync(file, 'utf8')
  const relFile = path.relative(repoRoot, file)
  const inDocs = file.startsWith(docsRoot + path.sep)

  for (const { target, line } of extractLinks(content)) {
    if (/^(https?:|mailto:|tel:|data:)/i.test(target)) continue
    if (target.startsWith('#')) {
      const anchor = decodeURIComponent(target.slice(1)).toLowerCase()
      if (!getSlugs(file).has(anchor)) {
        errors.push(`${relFile}:${line} -> broken self anchor "${target}"`)
      }
      continue
    }

    const [rawPath, rawAnchor] = target.split('#')
    const decodedPath = decodeURIComponent(rawPath)
    let resolved = null

    if (decodedPath.startsWith('/')) {
      if (inDocs) {
        resolved = resolveVitePressRoute(decodedPath)
      } else {
        const candidate = path.join(repoRoot, decodedPath.slice(1))
        if (fs.existsSync(candidate)) resolved = candidate
      }
    } else {
      const candidate = path.resolve(path.dirname(file), decodedPath)
      if (fs.existsSync(candidate)) {
        resolved = candidate
      } else if (inDocs && !path.extname(candidate) && fs.existsSync(`${candidate}.md`)) {
        resolved = `${candidate}.md`
      }
    }

    if (!resolved) {
      errors.push(`${relFile}:${line} -> missing target "${target}"`)
      continue
    }

    if (rawAnchor && resolved.endsWith('.md')) {
      const anchor = decodeURIComponent(rawAnchor).toLowerCase()
      if (!getSlugs(resolved).has(anchor)) {
        errors.push(`${relFile}:${line} -> missing anchor "#${rawAnchor}" in ${path.relative(repoRoot, resolved)}`)
      }
    }
  }
}

if (errors.length > 0) {
  console.error(`Found ${errors.length} broken internal Markdown link(s):`)
  for (const err of errors) console.error(`  - ${err}`)
  process.exit(1)
}

console.log(`Checked ${files.length} Markdown file(s): all internal links and anchors are valid.`)
