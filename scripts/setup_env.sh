#!/usr/bin/env bash
set -euo pipefail

ENV_NAME="${1:-tb}"

MIN_NODE="$(tr -d '[:space:]' < frontend/.nvmrc)"
if ! command -v node >/dev/null 2>&1; then
  echo "Node.js was not found. Install Node.js ${MIN_NODE} LTS or newer (https://nodejs.org) and re-run this script." >&2
  exit 1
fi
NODE_VERSION="$(node --version)"
NODE_MAJOR="${NODE_VERSION#v}"
NODE_MAJOR="${NODE_MAJOR%%.*}"
if [ "$NODE_MAJOR" -lt "$MIN_NODE" ]; then
  echo "Node.js ${NODE_VERSION} is too old. Install Node.js ${MIN_NODE} LTS or newer (https://nodejs.org) and re-run this script." >&2
  exit 1
fi
echo "Using Node.js: ${NODE_VERSION}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 was not found. Install Python 3.11+ first." >&2
  exit 1
fi

if [ ! -d "$ENV_NAME" ]; then
  python3 -m venv "$ENV_NAME"
fi

"$ENV_NAME/bin/python" -m pip install --upgrade pip

if [ -f requirements.txt ]; then
  "$ENV_NAME/bin/python" -m pip install -r requirements.txt
else
  "$ENV_NAME/bin/python" -m pip install fastapi uvicorn
  "$ENV_NAME/bin/python" -m pip freeze > requirements.txt
fi

"$ENV_NAME/bin/python" scripts/export_openapi.py

(
  cd frontend
  npm ci
  TB_SKIP_OPENAPI_EXPORT=1 npm run build
)

echo "Environment '$ENV_NAME' is ready and the web UI is built."
echo "Activate with: source $ENV_NAME/bin/activate"
