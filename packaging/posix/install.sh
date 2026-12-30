#!/usr/bin/env sh
set -eu

# Tourenbuch light — Zero-quarantine POSIX installer (macOS & Linux)
# Downloads and SHA-256-verifies the prebuilt .tar.gz release archive via curl
# (avoiding macOS browser com.apple.quarantine), installs or upgrades cleanly
# without touching user logbook data, links `tblight`, and creates a clickable
# ~/Applications/Tourenbuch light.command launcher on macOS.

REPO="${TB_REPO:-xtough/tblight}"

fail() {
    printf 'ERROR: %s\n' "$1" >&2
    exit 1
}

need_cmd() {
    command -v "$1" >/dev/null 2>&1 || fail "Required tool '$1' was not found in PATH."
}

compute_sha256() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}' | tr 'A-F' 'a-f'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}' | tr 'A-F' 'a-f'
    else
        fail "Neither 'sha256sum' nor 'shasum' was found in PATH."
    fi
}

shell_quote() {
    printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"
}

need_cmd curl
need_cmd tar

RAW_OS="${TB_OS:-$(uname -s)}"
RAW_ARCH="${TB_ARCH:-$(uname -m)}"

case "$RAW_OS" in
    Darwin|darwin|macos) OS="macos" ;;
    Linux|linux)         OS="linux" ;;
    *) fail "Unsupported operating system: $RAW_OS (supported: macOS, Linux)." ;;
esac

case "$RAW_ARCH" in
    arm64|aarch64) ARCH="arm64" ;;
    x86_64|amd64)  ARCH="x64" ;;
    *) fail "Unsupported CPU architecture: $RAW_ARCH (supported: arm64, x86_64)." ;;
esac

TARGET="${OS}-${ARCH}"
case "$TARGET" in
    macos-arm64|macos-x64|linux-x64) ;;
    *) fail "No prebuilt release archive is available for $TARGET yet. See SETUP.md for source installation." ;;
esac

VERSION="${TB_VERSION:-}"
if [ -z "$VERSION" ]; then
    LATEST_URL=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/${REPO}/releases/latest") \
        || fail "Failed to resolve the latest release version from GitHub."
    VERSION="${LATEST_URL##*/}"
fi

case "$VERSION" in
    v*) ;;
    *)  VERSION="v${VERSION}" ;;
esac

if [ "$VERSION" = "v" ] || [ "$VERSION" = "vlatest" ] || [ "$VERSION" = "vreleases" ]; then
    fail "Could not determine a valid release version tag (got '$VERSION'). Set TB_VERSION=vX.Y.Z to install a specific release."
fi

BASE_URL="${TB_BASE_URL:-https://github.com/${REPO}/releases/download/${VERSION}}"
BASE_URL="${BASE_URL%/}"
ARCHIVE_ROOT="tblight-${VERSION}-${TARGET}"
ARCHIVE_NAME="${ARCHIVE_ROOT}.tar.gz"
SHA_NAME="${ARCHIVE_NAME}.sha256"

if [ -n "${TB_INSTALL_DIR:-}" ]; then
    INSTALL_DIR="$TB_INSTALL_DIR"
elif [ "$OS" = "macos" ]; then
    INSTALL_DIR="${HOME}/Applications/TourenbuchLight"
else
    INSTALL_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/tblight"
fi

BIN_DIR="${TB_BIN_DIR:-${HOME}/.local/bin}"
APPS_DIR="${TB_APPLICATIONS_DIR:-${HOME}/Applications}"

TMP_ROOT="${TMPDIR:-/tmp}"
TMP_ROOT="${TMP_ROOT%/}"
TMP_DIR=$(mktemp -d "${TMP_ROOT}/tblight-install.XXXXXX")
cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT INT TERM

printf 'Installing Tourenbuch light %s (%s)...\n' "$VERSION" "$TARGET"
curl -fsSL "${BASE_URL}/${ARCHIVE_NAME}" -o "${TMP_DIR}/${ARCHIVE_NAME}" \
    || fail "Failed to download ${BASE_URL}/${ARCHIVE_NAME}."
curl -fsSL "${BASE_URL}/${SHA_NAME}" -o "${TMP_DIR}/${SHA_NAME}" \
    || fail "Failed to download ${BASE_URL}/${SHA_NAME}."

EXPECTED_SHA=$(awk 'NR==1 {print $1}' "${TMP_DIR}/${SHA_NAME}" | tr 'A-F' 'a-f')
ACTUAL_SHA=$(compute_sha256 "${TMP_DIR}/${ARCHIVE_NAME}")
if [ -z "$EXPECTED_SHA" ] || [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
    fail "SHA-256 checksum mismatch for ${ARCHIVE_NAME} (expected ${EXPECTED_SHA:-<empty>}, got ${ACTUAL_SHA})."
fi
printf 'Verified SHA-256 checksum.\n'

mkdir -p "${TMP_DIR}/extracted"
tar -xzf "${TMP_DIR}/${ARCHIVE_NAME}" -C "${TMP_DIR}/extracted"

STAGE_DIR="${TMP_DIR}/extracted/${ARCHIVE_ROOT}"
if [ ! -d "$STAGE_DIR" ] || [ ! -x "${STAGE_DIR}/tblight" ]; then
    fail "Archive did not contain expected ${ARCHIVE_ROOT}/tblight launcher."
fi

# Preserve portable TB6.sqlite if the user keeps one directly in INSTALL_DIR
if [ -f "${INSTALL_DIR}/TB6.sqlite" ]; then
    cp -p "${INSTALL_DIR}/TB6.sqlite" "${STAGE_DIR}/TB6.sqlite"
fi

INSTALL_PARENT=$(dirname "$INSTALL_DIR")
mkdir -p "$INSTALL_PARENT"

BACKUP_DIR="${INSTALL_DIR}.old.$$"
if [ -e "$INSTALL_DIR" ]; then
    mv "$INSTALL_DIR" "$BACKUP_DIR"
fi

if mv "$STAGE_DIR" "$INSTALL_DIR"; then
    rm -rf "$BACKUP_DIR"
else
    if [ -e "$BACKUP_DIR" ]; then
        mv "$BACKUP_DIR" "$INSTALL_DIR" || true
    fi
    fail "Failed to move extracted release into ${INSTALL_DIR}."
fi

mkdir -p "$BIN_DIR"
ln -sf "${INSTALL_DIR}/tblight" "${BIN_DIR}/tblight"

if [ "$OS" = "macos" ]; then
    mkdir -p "$APPS_DIR"
    COMMAND_FILE="${APPS_DIR}/Tourenbuch light.command"
    QUOTED_LAUNCHER=$(shell_quote "${INSTALL_DIR}/tblight")
    cat > "$COMMAND_FILE" <<EOF
#!/usr/bin/env sh
${QUOTED_LAUNCHER}
STATUS=\$?
if [ "\$STATUS" -ne 0 ]; then
    printf '\nTourenbuch light exited with status %s. Press Return to close...' "\$STATUS"
    read -r _
fi
exit "\$STATUS"
EOF
    chmod 0755 "$COMMAND_FILE"
fi

printf '\nTourenbuch light %s installed to:\n  %s\n' "$VERSION" "$INSTALL_DIR"
if [ "$OS" = "macos" ]; then
    printf '\nLaunch options:\n'
    printf '  - Finder:   Double-click %s/Tourenbuch light.command\n' "$APPS_DIR"
    printf '  - Terminal: %s/tblight\n' "$BIN_DIR"
else
    printf '\nLaunch:\n'
    printf '  %s/tblight\n' "$BIN_DIR"
fi

case ":${PATH:-}:" in
    *":${BIN_DIR}:"*) ;;
    *)
        printf '\nTip: Add %s to your PATH to run `tblight` from any folder:\n' "$BIN_DIR"
        printf '  export PATH="%s:$PATH"\n' "$BIN_DIR"
        ;;
esac
