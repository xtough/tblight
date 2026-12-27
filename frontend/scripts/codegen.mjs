import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import path from 'node:path'

const frontendDir = path.resolve(import.meta.dirname, '..')
const repoRoot = path.resolve(frontendDir, '..')
const openapiJsonPath = path.join(frontendDir, 'src', 'api', 'openapi.generated.json')
const schemaTsPath = path.join(frontendDir, 'src', 'api', 'schema.generated.ts')
const exportScriptPath = path.join(repoRoot, 'scripts', 'export_openapi.py')
const typekitCliPath = path.join(frontendDir, 'node_modules', 'openapi-typekit', 'dist', 'cli.js')

const fromFileOnly =
  process.argv.includes('--from-file') ||
  process.env.CI === 'true' ||
  process.env.TB_SKIP_OPENAPI_EXPORT === '1'

function resolvePython() {
  if (process.env.TB_PYTHON) return process.env.TB_PYTHON
  const venvCandidates = [
    path.join(repoRoot, 'tb', 'Scripts', 'python.exe'),
    path.join(repoRoot, 'tb', 'bin', 'python'),
    path.join(repoRoot, '.venv', 'Scripts', 'python.exe'),
    path.join(repoRoot, '.venv', 'bin', 'python'),
  ]
  for (const candidate of venvCandidates) {
    if (existsSync(candidate)) return candidate
  }
  return process.platform === 'win32' ? 'py' : 'python3'
}

if (!fromFileOnly) {
  const pythonExe = resolvePython()
  const exp = spawnSync(pythonExe, [exportScriptPath, openapiJsonPath], {
    cwd: repoRoot,
    stdio: 'inherit',
  })
  if (exp.error || exp.status !== 0) {
    const reason = exp.error ? exp.error.message : `exit code ${exp.status}`
    console.error(
      `Failed to export OpenAPI schema using '${pythonExe}' (${reason}). ` +
        `Ensure the 'tb' Python virtual environment is set up, set TB_PYTHON, ` +
        `or pass --from-file with a pre-exported ${path.relative(repoRoot, openapiJsonPath)}.`,
    )
    process.exit(exp.status ?? 1)
  }
}

if (!existsSync(openapiJsonPath)) {
  console.error(
    `Missing OpenAPI schema at ${openapiJsonPath}. ` +
      `Run 'python scripts/export_openapi.py' first or omit --from-file.`,
  )
  process.exit(1)
}

const gen = spawnSync(
  process.execPath,
  [typekitCliPath, openapiJsonPath, '-o', schemaTsPath, '--default-non-nullable', 'false'],
  {
    cwd: frontendDir,
    stdio: 'inherit',
  },
)
if (gen.error || gen.status !== 0) {
  if (gen.error) console.error(gen.error.message)
  process.exit(gen.status ?? 1)
}
