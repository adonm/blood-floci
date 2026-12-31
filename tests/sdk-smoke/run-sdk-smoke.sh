#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SMOKE_DIR="${ROOT_DIR}/tests/sdk-smoke"
BIN="${FLOCI_BIN:-${ROOT_DIR}/build/blood-floci}"
PORT="${FLOCI_SMOKE_PORT:-14572}"
ENDPOINT="http://127.0.0.1:${PORT}"

if [[ ! -x "${BIN}" ]]; then
  echo "error: blood-floci binary not found at ${BIN}; run 'mise run build' first" >&2
  exit 1
fi

LOG_FILE="$(mktemp "${TMPDIR:-/tmp/opencode}/floci-sdk-smoke.XXXXXX.log")"
FLOCI_PID=""
cleanup() {
  local rc=$?
  if [[ -n "${FLOCI_PID}" ]] && kill -0 "${FLOCI_PID}" 2>/dev/null; then
    kill "${FLOCI_PID}" 2>/dev/null || true
    wait "${FLOCI_PID}" 2>/dev/null || true
  fi
  rm -f "${LOG_FILE}"
  exit "${rc}"
}
trap cleanup EXIT

echo "==> Starting blood-floci (--tls dual HTTP+HTTPS+H2+WS) on ${ENDPOINT}"
"${BIN}" --port "${PORT}" --mqtt-port 0 --tls >"${LOG_FILE}" 2>&1 &
FLOCI_PID=$!

for _ in $(seq 1 50); do
  if curl -sf "${ENDPOINT}/_floci/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.1
done
curl -sf "${ENDPOINT}/_floci/health" >/dev/null

export FLOCI_ENDPOINT="${ENDPOINT}"
export NODE_TLS_REJECT_UNAUTHORIZED=0

echo "==> 1. Node.js smoke (HTTP/1.1 + HTTPS TLS 1.3 + HTTP/2 h2c & h2 ALPN)"
node "${SMOKE_DIR}/node-smoke.mjs"

echo "==> 2. Python boto3 smoke"
if python3 -c "import boto3" 2>/dev/null; then
  python3 "${SMOKE_DIR}/python_smoke.py"
elif command -v uv >/dev/null 2>&1; then
  uv run --with boto3 python3 "${SMOKE_DIR}/python_smoke.py"
else
  echo "skip: neither boto3 nor uv available"
fi

echo "==> 3. Go aws-sdk-go-v2 smoke"
if command -v go >/dev/null 2>&1; then
  (cd "${SMOKE_DIR}/go" && go mod tidy && go test -v ./...)
else
  echo "skip: go not installed"
fi

echo "==> 4. AWS CLI v2 smoke"
if command -v aws >/dev/null 2>&1; then
  AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1 \
    AWS_ENDPOINT_URL="${ENDPOINT}" aws sts get-caller-identity --query 'Account' --output text | grep -qx '000000000000'
  echo "PASS aws-cli smoke"
fi

echo "==> Multi-SDK smoke suite PASSED!"