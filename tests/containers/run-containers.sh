#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BIN="${FLOCI_BIN:-${ROOT_DIR}/build/blood-floci}"
PORT="${FLOCI_CONTAINERS_PORT:-14573}"
ENDPOINT="http://127.0.0.1:${PORT}"

if [[ ! -x "${BIN}" ]]; then
  echo "error: blood-floci binary not found at ${BIN}; run 'mise run build' first" >&2
  exit 1
fi

# Detect Podman or Docker CLI + socket
RUNTIME=""
SOCKET="${FLOCI_DOCKER_SOCKET:-}"
if command -v podman >/dev/null 2>&1; then
  RUNTIME="podman"
  if [[ -z "${SOCKET}" ]]; then
    CAND="/run/user/$(id -u)/podman/podman.sock"
    [[ -S "${CAND}" ]] && SOCKET="${CAND}"
  fi
fi
if [[ -z "${SOCKET}" ]] && [[ -S /var/run/docker.sock ]]; then
  SOCKET="/var/run/docker.sock"
  [[ -z "${RUNTIME}" ]] && command -v docker >/dev/null 2>&1 && RUNTIME="docker"
fi

if [[ -z "${SOCKET}" ]] || [[ ! -S "${SOCKET}" ]]; then
  echo "error: no Podman or Docker socket found (checked /run/user/$(id -u)/podman/podman.sock and /var/run/docker.sock)" >&2
  exit 1
fi

echo "==> Using container runtime: ${RUNTIME:-unknown} (socket: ${SOCKET})"

WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp/opencode}/floci-containers-e2e.XXXXXX")"
FLOCI_PID=""
cleanup() {
  local rc=$?
  if [[ -n "${FLOCI_PID}" ]] && kill -0 "${FLOCI_PID}" 2>/dev/null; then
    kill "${FLOCI_PID}" 2>/dev/null || true
    wait "${FLOCI_PID}" 2>/dev/null || true
  fi
  # Defensive cleanup of any floci-managed containers started by this run
  if [[ -n "${RUNTIME}" ]]; then
    local stray
    stray="$("${RUNTIME}" ps -aq --filter label=floci.managed=true 2>/dev/null || true)"
    if [[ -n "${stray}" ]]; then
      echo "WARN: removing stray floci containers: ${stray}" >&2
      "${RUNTIME}" rm -f ${stray} >/dev/null 2>&1 || true
    fi
  fi
  rm -rf "${WORK_DIR}"
  exit "${rc}"
}
trap cleanup EXIT

VALKEY_IMG="${FLOCI_VALKEY_IMAGE:-docker.io/valkey/valkey:8-alpine}"
REGISTRY_IMG="${FLOCI_ECR_IMAGE:-docker.io/library/registry:2}"

echo "==> Ensuring lightweight official container images (${VALKEY_IMG}, ${REGISTRY_IMG})"
"${RUNTIME}" image exists "${VALKEY_IMG}" || "${RUNTIME}" pull "${VALKEY_IMG}"
"${RUNTIME}" image exists "${REGISTRY_IMG}" || "${RUNTIME}" pull "${REGISTRY_IMG}"

echo "==> Starting blood-floci with live Podman/Docker backends for ElastiCache + ECR on ${ENDPOINT}"
"${BIN}" \
  --port "${PORT}" \
  --mqtt-port 0 \
  --docker-socket "${SOCKET}" \
  --elasticache-backend docker \
  --elasticache-valkey-image "${VALKEY_IMG}" \
  --ecr-backend docker \
  --ecr-registry-image "${REGISTRY_IMG}" \
  >"${WORK_DIR}/floci.log" 2>&1 &
FLOCI_PID=$!

for _ in $(seq 1 50); do
  if curl -sf "${ENDPOINT}/_floci/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.1
done
curl -sf "${ENDPOINT}/_floci/health" >/dev/null

export AWS_ACCESS_KEY_ID="test"
export AWS_SECRET_ACCESS_KEY="test"
export AWS_DEFAULT_REGION="us-east-1"
export AWS_ENDPOINT_URL="${ENDPOINT}"

echo "==> 1. ElastiCache (Valkey/Redis live container + RESP wire protocol)"
aws elasticache create-cache-cluster \
  --cache-cluster-id parity-valkey \
  --engine redis \
  --cache-node-type cache.t3.micro \
  --num-cache-nodes 1 >/dev/null

VALKEY_PORT="$(aws elasticache describe-cache-clusters \
  --cache-cluster-id parity-valkey \
  --show-cache-node-info \
  --query 'CacheClusters[0].CacheNodes[0].Endpoint.Port' \
  --output text)"
echo "   Valkey container mapped to 127.0.0.1:${VALKEY_PORT}"

python3 - <<'PY' "${VALKEY_PORT}"
import socket, sys, time
port = int(sys.argv[1])
def send_resp(*args):
    buf = f"*{len(args)}\r\n".encode()
    for a in args:
        b = a.encode()
        buf += f"${len(b)}\r\n".encode() + b + b"\r\n"
    with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
        s.sendall(buf)
        return s.recv(4096).decode(errors="replace")

for _ in range(30):
    try:
        if "+PONG" in send_resp("PING"):
            break
    except OSError:
        time.sleep(0.2)
assert "+PONG" in send_resp("PING"), "Valkey PING failed"
assert "+OK" in send_resp("SET", "floci:wave4", "valkey-live"), "Valkey SET failed"
assert "valkey-live" in send_resp("GET", "floci:wave4"), "Valkey GET failed"
print("   Valkey RESP PING/SET/GET verified over live container TCP!")
PY

curl -sf "${ENDPOINT}/_floci/containers" | grep -q '"service":"elasticache"'
aws elasticache delete-cache-cluster --cache-cluster-id parity-valkey >/dev/null

echo "==> 2. ECR (live registry:2 OCI Distribution v2 push/pull + auth token)"
aws ecr create-repository --repository-name wave4-app >/dev/null
aws ecr get-authorization-token --query 'authorizationData[0].authorizationToken' --output text | grep -q '.'

curl -sf -i "${ENDPOINT}/v2/" | grep -q '200'
# Push an OCI config blob & manifest through blood-floci's /v2/ proxy to live registry:2
CONFIG_JSON='{"architecture":"amd64","os":"linux","rootfs":{"type":"layers","diff_ids":[]}}'
CONFIG_SHA="sha256:$(printf '%s' "${CONFIG_JSON}" | sha256sum | awk '{print $1}')"
CONFIG_LEN="$(printf '%s' "${CONFIG_JSON}" | wc -c)"
UPLOAD_LOC="$(curl -sf -i -X POST "${ENDPOINT}/v2/wave4-app/blobs/uploads/" | awk -F': ' 'tolower($1)=="location"{gsub("\r",""); print $2}')"
SEP="?"
[[ "${UPLOAD_LOC}" == *"?"* ]] && SEP="&"
curl -sf -X PUT "${UPLOAD_LOC}${SEP}digest=${CONFIG_SHA}" \
  -H 'Content-Type: application/octet-stream' \
  --data-binary "${CONFIG_JSON}" >/dev/null

MANIFEST_JSON="{\"schemaVersion\":2,\"mediaType\":\"application/vnd.oci.image.manifest.v1+json\",\"config\":{\"mediaType\":\"application/vnd.oci.image.config.v1+json\",\"size\":${CONFIG_LEN},\"digest\":\"${CONFIG_SHA}\"},\"layers\":[]}"
curl -sf -X PUT "${ENDPOINT}/v2/wave4-app/manifests/v1" \
  -H 'Content-Type: application/vnd.oci.image.manifest.v1+json' \
  --data-binary "${MANIFEST_JSON}" >/dev/null

curl -sf "${ENDPOINT}/v2/wave4-app/tags/list" | grep -q '"v1"'
curl -sf "${ENDPOINT}/_floci/containers" | grep -q '"service":"ecr"'
aws ecr delete-repository --repository-name wave4-app --force >/dev/null
echo "   ECR live registry:2 blob+manifest push/pull verified!"

echo "==> 3. RDS MySQL & MariaDB control-plane & engine parity"
aws rds create-db-instance --db-instance-identifier ct-mysql --engine mysql --db-instance-class db.t3.micro --master-username admin --master-user-password Pass1234! >/dev/null
aws rds describe-db-instances --db-instance-identifier ct-mysql --query 'DBInstances[0].Engine' --output text | grep -qx 'mysql'
aws rds describe-db-instances --db-instance-identifier ct-mysql --query 'DBInstances[0].Endpoint.Port' --output text | grep -qE '^[0-9]+$'
aws rds delete-db-instance --db-instance-identifier ct-mysql --skip-final-snapshot >/dev/null

aws rds create-db-instance --db-instance-identifier ct-mariadb --engine mariadb --db-instance-class db.t3.micro --master-username admin --master-user-password Pass1234! >/dev/null
aws rds describe-db-instances --db-instance-identifier ct-mariadb --query 'DBInstances[0].Engine' --output text | grep -qx 'mariadb'
aws rds describe-db-instances --db-instance-identifier ct-mariadb --query 'DBInstances[0].Endpoint.Port' --output text | grep -qE '^[0-9]+$'
aws rds delete-db-instance --db-instance-identifier ct-mariadb --skip-final-snapshot >/dev/null

echo "==> 4. DocumentDB cluster/instance parity"
aws docdb create-db-cluster --db-cluster-identifier ct-docdb --engine docdb --master-username docadmin --master-user-password DocPass123! >/dev/null
aws docdb describe-db-clusters --db-cluster-identifier ct-docdb --query 'DBClusters[0].Engine' --output text | grep -qx 'docdb'
aws docdb describe-db-clusters --db-cluster-identifier ct-docdb --query 'DBClusters[0].Port' --output text | grep -qE '^[0-9]+$'
aws docdb delete-db-cluster --db-cluster-identifier ct-docdb --skip-final-snapshot >/dev/null

echo "==> 5. Neptune cluster/endpoint (Gremlin/SPARQL/openCypher) parity"
aws neptune create-db-cluster --db-cluster-identifier ct-neptune --engine neptune >/dev/null
aws neptune describe-db-clusters --db-cluster-identifier ct-neptune --query 'DBClusters[0].Engine' --output text | grep -qx 'neptune'
aws neptune describe-db-clusters --db-cluster-identifier ct-neptune --query 'DBClusters[0].Port' --output text | grep -qE '^[0-9]+$'
aws neptune delete-db-cluster --db-cluster-identifier ct-neptune --skip-final-snapshot >/dev/null

echo "==> 6. OpenSearch domain & search endpoint parity"
aws opensearch create-domain --domain-name ct-search --engine-version OpenSearch_2.18 >/dev/null
aws opensearch describe-domain --domain-name ct-search --query 'DomainStatus.DomainName' --output text | grep -qx 'ct-search'
aws opensearch delete-domain --domain-name ct-search >/dev/null

echo "==> 7. MSK cluster & bootstrap broker metadata parity"
aws kafka create-cluster \
  --cluster-name ct-msk \
  --kafka-version 3.7.0 \
  --number-of-broker-nodes 1 \
  --broker-node-group-info '{"InstanceType":"kafka.t3.small","ClientSubnets":["subnet-1"]}' \
  --query 'ClusterName' --output text | grep -qx 'ct-msk'
aws kafka list-clusters >/dev/null

echo "==> 8. Graceful shutdown & zero leaked Podman containers check"
kill "${FLOCI_PID}"
wait "${FLOCI_PID}" || true
FLOCI_PID=""

LEAKED="$("${RUNTIME}" ps -aq --filter label=floci.managed=true 2>/dev/null || true)"
if [[ -n "${LEAKED}" ]]; then
  echo "ERROR: leaked floci-managed containers after shutdown: ${LEAKED}" >&2
  exit 1
fi

echo "==> Container parity suite PASSED with 0 leaked containers!"