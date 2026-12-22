#!/usr/bin/env bash
set -Eeuo pipefail

# Public GitHub bootstrapper: downloads a fixed package and verifies its SHA256.
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
[[ "$EUID" -eq 0 ]] || fail "Run as root: sudo bash install-from-github.sh OWNER REPO [BRANCH]"
OWNER="${1:-}"
REPO="${2:-}"
REF="${3:-main}"
[[ "$OWNER" =~ ^[A-Za-z0-9-]{1,39}$ && "$OWNER" != -* && "$OWNER" != *- ]] || fail "Invalid GitHub owner."
[[ "$REPO" =~ ^[A-Za-z0-9._-]{1,100}$ ]] || fail "Invalid GitHub repository name."
[[ "$REF" =~ ^[A-Za-z0-9._-]{1,80}$ ]] || fail "Invalid branch/tag. Use a simple ref such as main."

if ! command -v curl >/dev/null 2>&1 || ! command -v unzip >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y ca-certificates curl unzip
fi
TMP_DIR="$(mktemp -d /tmp/xray-reseller-github-install.XXXXXX)"
trap 'rm -rf "$TMP_DIR"' EXIT
BASE="https://raw.githubusercontent.com/${OWNER}/${REPO}/${REF}"
ZIP_NAME="xray-reseller-ubuntu-v1.1.0.zip"
printf '\nDownloading Xray Reseller v1.1.0 from %s/%s (%s)...\n' "$OWNER" "$REPO" "$REF"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
  "$BASE/$ZIP_NAME" -o "$TMP_DIR/$ZIP_NAME"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
  "$BASE/SHA256SUMS.txt" -o "$TMP_DIR/SHA256SUMS.txt"
(
  cd "$TMP_DIR"
  grep -F "  $ZIP_NAME" SHA256SUMS.txt >/dev/null || fail "Checksum entry missing for $ZIP_NAME."
  sha256sum --check --status SHA256SUMS.txt || fail "SHA256 verification failed. Do not install this package."
)
unzip -tq "$TMP_DIR/$ZIP_NAME" || fail "Downloaded ZIP is corrupted."
mkdir -p "$TMP_DIR/package"
unzip -q "$TMP_DIR/$ZIP_NAME" -d "$TMP_DIR/package"
INSTALL_SCRIPT="$(find "$TMP_DIR/package" -mindepth 2 -maxdepth 3 -type f -name install.sh -print -quit)"
[[ -n "$INSTALL_SCRIPT" ]] || fail "install.sh not found inside package."
PACKAGE_DIR="$(dirname "$INSTALL_SCRIPT")"
[[ -f "$PACKAGE_DIR/payload/database/xray_reseller.empty.db" ]] || fail "Raw empty database template missing."
[[ -f "$PACKAGE_DIR/payload/xray-reseller/backend/main.py" ]] || fail "Reseller backend missing."
printf '\nDownloaded archive SHA256:\n'
sha256sum "$TMP_DIR/$ZIP_NAME"
printf '\nA NEW empty SQLite database will be installed. Existing databases will not be overwritten.\n'
printf 'Starting the installation wizard...\n\n'
bash "$INSTALL_SCRIPT"
