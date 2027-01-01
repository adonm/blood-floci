#!/bin/sh
set -eu

REPO="${BLOOD_FLOCI_REPO:-adonm/blood-floci}"
VERSION="${BLOOD_FLOCI_VERSION:-latest}"
INSTALL_DIR="${BLOOD_FLOCI_INSTALL_DIR:-$HOME/.local/bin}"
ACTION="install"
ALIAS_FLOCI=0
ARCHIVE_OVERRIDE=""
CHECKSUMS_OVERRIDE=""

say() {
  printf '%s\n' "$*"
}

fail() {
  printf 'blood-floci install: error: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Install or uninstall blood-floci (Pure-Blood Local AWS Emulator).

USAGE:
  install.sh [install|uninstall] [OPTIONS]

OPTIONS:
  --version <TAG>     Release tag to install (default: BLOOD_FLOCI_VERSION or latest)
  --dir <PATH>        Install directory (default: BLOOD_FLOCI_INSTALL_DIR or ~/.local/bin)
  --repo <OWNER/REPO> GitHub repository (default: BLOOD_FLOCI_REPO or adonm/blood-floci)
  --alias-floci       Also symlink `floci-aws` -> `blood-floci` in the install directory
  --archive <FILE>    Install from a local .tar.gz release archive instead of downloading
  --checksums <FILE>  Local SHA256SUMS.txt to verify --archive against
  -h, --help          Show this help

EXAMPLES:
  curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh
  curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | BLOOD_FLOCI_VERSION=v0.5.0 sh
  curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh -s -- --alias-floci
  curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh -s -- uninstall
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    install | uninstall)
      ACTION="$1"
      shift
      ;;
    --version)
      [ $# -ge 2 ] || fail "--version requires a value."
      VERSION="$2"
      shift 2
      ;;
    --dir)
      [ $# -ge 2 ] || fail "--dir requires a directory path."
      INSTALL_DIR="$2"
      shift 2
      ;;
    --repo)
      [ $# -ge 2 ] || fail "--repo requires OWNER/REPO."
      REPO="$2"
      shift 2
      ;;
    --alias-floci)
      ALIAS_FLOCI=1
      shift
      ;;
    --archive)
      [ $# -ge 2 ] || fail "--archive requires a file path."
      ARCHIVE_OVERRIDE="$2"
      shift 2
      ;;
    --checksums)
      [ $# -ge 2 ] || fail "--checksums requires a file path."
      CHECKSUMS_OVERRIDE="$2"
      shift 2
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      fail "unknown argument: $1 (run with --help for usage)"
      ;;
  esac
done

if [ "$ACTION" = "uninstall" ]; then
  BIN_PATH="${INSTALL_DIR}/blood-floci"
  ALIAS_PATH="${INSTALL_DIR}/floci-aws"
  if [ -e "$BIN_PATH" ] || [ -L "$BIN_PATH" ]; then
    rm -f "$BIN_PATH"
    say "Removed ${BIN_PATH}"
  else
    say "Not installed at ${BIN_PATH}"
  fi
  if [ -L "$ALIAS_PATH" ]; then
    LINK_TARGET="$(readlink "$ALIAS_PATH" 2>/dev/null || true)"
    case "$LINK_TARGET" in
      blood-floci | "$BIN_PATH")
        rm -f "$ALIAS_PATH"
        say "Removed symlink ${ALIAS_PATH}"
        ;;
    esac
  fi
  exit 0
fi

detect_target() {
  os_raw="$(uname -s)"
  arch_raw="$(uname -m)"

  case "$os_raw" in
    Linux) os="linux" ;;
    Darwin) os="macos" ;;
    *) fail "unsupported operating system: ${os_raw} (supported: Linux, macOS)" ;;
  esac

  case "$arch_raw" in
    x86_64 | amd64) arch="x86_64" ;;
    aarch64 | arm64) arch="arm64" ;;
    *) fail "unsupported architecture: ${arch_raw} (supported: x86_64, arm64)" ;;
  esac

  if [ "$os" = "macos" ] && [ "$arch" != "arm64" ]; then
    fail "macOS prebuilt binaries currently support arm64 only (detected: ${arch_raw})"
  fi

  printf '%s-%s\n' "$os" "$arch"
}

download() {
  url="$1"
  dest="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url" -o "$dest"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$dest" "$url"
  else
    fail "either curl or wget is required to download release artifacts."
  fi
}

resolve_latest_tag() {
  latest_url="https://github.com/${REPO}/releases/latest"
  if command -v curl >/dev/null 2>&1; then
    eff_url="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$latest_url")"
  elif command -v wget >/dev/null 2>&1; then
    eff_url="$(wget --max-redirect=5 -S -O /dev/null "$latest_url" 2>&1 | awk '/^  Location:/ {loc=$2} END {print loc}' | tr -d '\r')"
  else
    fail "either curl or wget is required to resolve the latest release."
  fi
  tag="${eff_url##*/}"
  if [ -z "$tag" ] || [ "$tag" = "latest" ]; then
    fail "could not resolve latest release tag from ${latest_url}"
  fi
  printf '%s\n' "$tag"
}

verify_sha256() {
  archive_path="$1"
  sums_path="$2"
  archive_name="$(basename "$archive_path")"
  expected="$(awk -v f="$archive_name" '$2 == f || $2 == "*" f { print $1; exit }' "$sums_path")"
  [ -n "$expected" ] || fail "checksum entry for ${archive_name} not found in ${sums_path}"

  if command -v sha256sum >/dev/null 2>&1; then
    actual="$(sha256sum "$archive_path" | awk '{print $1}')"
  elif command -v shasum >/dev/null 2>&1; then
    actual="$(shasum -a 256 "$archive_path" | awk '{print $1}')"
  elif command -v openssl >/dev/null 2>&1; then
    actual="$(openssl dgst -sha256 "$archive_path" | awk '{print $NF}')"
  else
    fail "sha256sum, shasum, or openssl is required to verify download integrity."
  fi

  [ "$actual" = "$expected" ] || fail "SHA-256 mismatch for ${archive_name} (expected ${expected}, got ${actual})"
}

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/blood-floci-install.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT INT TERM

if [ -n "$ARCHIVE_OVERRIDE" ]; then
  [ -f "$ARCHIVE_OVERRIDE" ] || fail "archive not found: ${ARCHIVE_OVERRIDE}"
  ARCHIVE_FILE="$ARCHIVE_OVERRIDE"
  if [ -n "$CHECKSUMS_OVERRIDE" ]; then
    [ -f "$CHECKSUMS_OVERRIDE" ] || fail "checksums file not found: ${CHECKSUMS_OVERRIDE}"
    verify_sha256 "$ARCHIVE_FILE" "$CHECKSUMS_OVERRIDE"
    say "Verified SHA-256 for $(basename "$ARCHIVE_FILE")"
  fi
else
  TARGET="$(detect_target)"
  if [ "$VERSION" = "latest" ]; then
    TAG="$(resolve_latest_tag)"
  else
    case "$VERSION" in
      v*) TAG="$VERSION" ;;
      *) TAG="v${VERSION}" ;;
    esac
  fi

  ARCHIVE_NAME="blood-floci-${TAG}-${TARGET}.tar.gz"
  BASE_URL="https://github.com/${REPO}/releases/download/${TAG}"
  ARCHIVE_FILE="${TMP_DIR}/${ARCHIVE_NAME}"
  SUMS_FILE="${TMP_DIR}/SHA256SUMS.txt"

  say "Downloading blood-floci ${TAG} (${TARGET})..."
  download "${BASE_URL}/${ARCHIVE_NAME}" "$ARCHIVE_FILE"
  download "${BASE_URL}/SHA256SUMS.txt" "$SUMS_FILE"
  verify_sha256 "$ARCHIVE_FILE" "$SUMS_FILE"
  say "Verified SHA-256 checksum."
fi

EXTRACT_DIR="${TMP_DIR}/extract"
mkdir -p "$EXTRACT_DIR"
tar -xzf "$ARCHIVE_FILE" -C "$EXTRACT_DIR"

FOUND_BIN="$(find "$EXTRACT_DIR" -type f -name 'blood-floci' | head -n 1)"
[ -n "$FOUND_BIN" ] || fail "archive did not contain a 'blood-floci' binary."

mkdir -p "$INSTALL_DIR"
TMP_BIN="${INSTALL_DIR}/.blood-floci.tmp.$$"
cp "$FOUND_BIN" "$TMP_BIN"
chmod 0755 "$TMP_BIN"
mv -f "$TMP_BIN" "${INSTALL_DIR}/blood-floci"

if [ "$ALIAS_FLOCI" -eq 1 ]; then
  ln -sf "blood-floci" "${INSTALL_DIR}/floci-aws"
  say "Linked ${INSTALL_DIR}/floci-aws -> blood-floci"
fi

INSTALLED_VER="$("${INSTALL_DIR}/blood-floci" --version 2>/dev/null || printf 'blood-floci')"
say "Installed ${INSTALLED_VER} to ${INSTALL_DIR}/blood-floci"

case ":${PATH:-}:" in
  *":${INSTALL_DIR}:"*) ;;
  *)
    say ""
    say "Add ${INSTALL_DIR} to your PATH:"
    say "  export PATH=\"${INSTALL_DIR}:\$PATH\""
    ;;
esac

say ""
say "Quick start:"
say "  blood-floci                      # start on :4566 (HTTP) + :1883 (MQTT)"
say "  eval \"\$(blood-floci env)\"        # point AWS CLI & SDKs at blood-floci"