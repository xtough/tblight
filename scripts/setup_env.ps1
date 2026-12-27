Param(
    [string]$EnvName = "tb"
)

$ErrorActionPreference = "Stop"

$minNode = [int]((Get-Content "frontend/.nvmrc" -Raw).Trim())
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw "Node.js was not found. Install Node.js $minNode LTS or newer (https://nodejs.org) and re-run this script."
}
$nodeVersion = (node --version).Trim()
$nodeMajor = [int]($nodeVersion.TrimStart("v").Split(".")[0])
if ($nodeMajor -lt $minNode) {
    throw "Node.js $nodeVersion is too old. Install Node.js $minNode LTS or newer (https://nodejs.org) and re-run this script."
}
Write-Output "Using Node.js: $nodeVersion"

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python launcher 'py' was not found. Install Python 3.11+ first."
}

$basePython = (py -c "import sys; print(sys.executable)")
if (-not (Test-Path $basePython)) {
    throw "Python launcher resolved to '$basePython', which does not exist. Check your Python installation."
}
Write-Output "Using Python: $basePython"

$pythonExe = Join-Path $EnvName "Scripts\python.exe"

if (Test-Path $EnvName) {
    $cfg = Join-Path $EnvName "pyvenv.cfg"
    $homeDir = (Get-Content $cfg | Select-String '^home\s*=\s*(.+)$').Matches[0].Groups[1].Value.Trim()
    if (-not (Test-Path (Join-Path $homeDir "python.exe"))) {
        Write-Output "Existing venv '$EnvName' is broken (base Python missing), recreating..."
        Remove-Item -Recurse -Force $EnvName
    }
}

if (-not (Test-Path $EnvName)) {
    & $basePython -m venv $EnvName
}
& $pythonExe -m pip install --upgrade pip

if (Test-Path "requirements.txt") {
    & $pythonExe -m pip install -r requirements.txt
} else {
    & $pythonExe -m pip install fastapi uvicorn
    & $pythonExe -m pip freeze | Out-File -Encoding ascii requirements.txt
}

& $pythonExe scripts/export_openapi.py
if ($LASTEXITCODE -ne 0) { throw "OpenAPI schema export failed (exit $LASTEXITCODE)." }

$prevSkipExport = $env:TB_SKIP_OPENAPI_EXPORT
$env:TB_SKIP_OPENAPI_EXPORT = "1"
Push-Location frontend
try {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw "npm ci failed (exit $LASTEXITCODE). Check that frontend/package-lock.json matches frontend/package.json." }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed (exit $LASTEXITCODE)." }
} finally {
    Pop-Location
    if ($null -eq $prevSkipExport) {
        Remove-Item Env:TB_SKIP_OPENAPI_EXPORT -ErrorAction SilentlyContinue
    } else {
        $env:TB_SKIP_OPENAPI_EXPORT = $prevSkipExport
    }
}

Write-Output "Environment '$EnvName' is ready and the web UI is built."
Write-Output "Activate with: .\\$EnvName\\Scripts\\Activate.ps1"
