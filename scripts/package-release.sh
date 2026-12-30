#!/usr/bin/env bash
set -euo pipefail

TAG=""
TARGET=""
OUT_DIR="dist"
BINARY=""

usage() {
  cat <<'EOF'
Package a release tarball for blood-floci.

USAGE:
  package-release.sh --tag <TAG> --target <TARGET> [--out-dir <DIR>] [--binary <PATH>]
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --tag) TAG="$2"; shift 2 ;;
    --target) TARGET="$2"; shift 2 ;;
    --out-dir) OUT_DIR="$2"; shift 2 ;;
    --binary) BINARY="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

[[ -n "$TAG" ]] || { echo "--tag is required" >&2; exit 2; }
[[ -n "$TARGET" ]] || { echo "--target is required" >&2; exit 2; }

if [[ -z "$BINARY" ]]; then
  mkdir -p build
  blood build pkg/gateway -o build/blood-floci
  BINARY="build/blood-floci"
fi

[[ -x "$BINARY" ]] || { echo "binary not executable: $BINARY" >&2; exit 1; }

# Verify binary works before packaging
"$BINARY" --version
"$BINARY" env | grep -q 'AWS_ENDPOINT_URL='

PKG_NAME="blood-floci-${TAG}-${TARGET}"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/blood-floci-pkg.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "${STAGE}/${PKG_NAME}/bin" "${OUT_DIR}"
install -m 0755 "$BINARY" "${STAGE}/${PKG_NAME}/bin/blood-floci"
install -m 0644 LICENSE "${STAGE}/${PKG_NAME}/LICENSE"
install -m 0644 README.md "${STAGE}/${PKG_NAME}/README.md"

ARCHIVE="${OUT_DIR}/${PKG_NAME}.tar.gz"
tar -czf "$ARCHIVE" -C "$STAGE" "$PKG_NAME"
ls -lh "$ARCHIVE"