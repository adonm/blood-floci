#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TF_DIR="${ROOT_DIR}/tests/iac/terraform"
BIN="${FLOCI_BIN:-${ROOT_DIR}/build/blood-floci}"
PORT="${FLOCI_TF_PORT:-14570}"
ENDPOINT="http://127.0.0.1:${PORT}"

if [[ ! -x "${BIN}" ]]; then
  echo "error: blood-floci binary not found at ${BIN}; run 'mise run build' first" >&2
  exit 1
fi

if command -v terraform >/dev/null 2>&1 && terraform version >/dev/null 2>&1; then
  TF_CMD=(terraform)
elif command -v mise >/dev/null 2>&1; then
  TF_CMD=(mise x terraform@1.17.1 -- terraform)
else
  echo "error: terraform not found in PATH or mise" >&2
  exit 1
fi

WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp/opencode}/floci-tf-e2e.XXXXXX")"
export TF_PLUGIN_CACHE_DIR="${TF_PLUGIN_CACHE_DIR:-/tmp/opencode/tf-plugin-cache}"
mkdir -p "${TF_PLUGIN_CACHE_DIR}"

FLOCI_PID=""
cleanup() {
  local rc=$?
  if [[ -n "${FLOCI_PID}" ]] && kill -0 "${FLOCI_PID}" 2>/dev/null; then
    kill "${FLOCI_PID}" 2>/dev/null || true
    wait "${FLOCI_PID}" 2>/dev/null || true
  fi
  rm -rf "${WORK_DIR}"
  exit "${rc}"
}
trap cleanup EXIT

cp "${TF_DIR}/main.tf" "${WORK_DIR}/main.tf"
python3 - <<'PY' "${WORK_DIR}/lambda_payload.zip"
import sys, zipfile
code = """exports.handler = async (event) => ({
  statusCode: 200,
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify({
    ok: true,
    table: process.env.ORDERS_TABLE || '',
    bucket: process.env.BUCKET_NAME || '',
    path: event.rawPath || event.path || '/',
  }),
});
"""
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as zf:
    zf.writestr("index.js", code)
PY

echo "==> Starting blood-floci on ${ENDPOINT}"
"${BIN}" --port "${PORT}" --mqtt-port 0 >"${WORK_DIR}/floci.log" 2>&1 &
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

cd "${WORK_DIR}"
echo "==> terraform init"
"${TF_CMD[@]}" init -input=false -no-color

echo "==> terraform apply"
"${TF_CMD[@]}" apply -auto-approve -input=false -no-color \
  -var="endpoint_url=${ENDPOINT}" \
  -var="lambda_zip_path=${WORK_DIR}/lambda_payload.zip"

API_ID="$("${TF_CMD[@]}" output -raw api_id)"
QUEUE_URL="$("${TF_CMD[@]}" output -raw queue_url)"
echo "==> Verifying created resources via AWS CLI & live HTTP"

aws iam get-role --role-name floci-tf-lambda-role --query 'Role.RoleName' --output text | grep -qx 'floci-tf-lambda-role'
aws s3api get-object --bucket floci-tf-artifacts-bucket --key config/hello.json "${WORK_DIR}/hello.json" >/dev/null
grep -q 'blood-floci' "${WORK_DIR}/hello.json"
aws dynamodb get-item --table-name floci-tf-orders --key '{"orderId":{"S":"ord-001"}}' --query 'Item.status.S' --output text | grep -qx 'CONFIRMED'
aws sqs get-queue-attributes --queue-url "${QUEUE_URL}" --attribute-names QueueArn --query 'Attributes.QueueArn' --output text | grep -q 'floci-tf-events-queue'
aws sns list-topics --query 'Topics[].TopicArn' --output text | grep -q 'floci-tf-order-events'
aws events list-rules --query 'Rules[].Name' --output text | grep -q 'floci-tf-order-rule'
aws rds describe-db-instances --db-instance-identifier floci-tf-pg --query 'DBInstances[0].Engine' --output text | grep -qx 'postgres'
aws cloudformation describe-stacks --stack-name floci-tf-config-stack --query 'Stacks[0].StackStatus' --output text | grep -q 'CREATE_COMPLETE'
aws ssm get-parameter --name /floci/tf/cfn-check --query 'Parameter.Value' --output text | grep -qx 'provisioned-via-tf-and-cfn'

echo "==> Verifying live API Gateway v2 -> Lambda invocation"
APIGW_BODY="$(curl -sf "${ENDPOINT}/execute-api/${API_ID}/prod/hello")"
echo "API Gateway response: ${APIGW_BODY}"
echo "${APIGW_BODY}" | grep -q '"ok":true'
echo "${APIGW_BODY}" | grep -q 'floci-tf-orders'

echo "==> terraform destroy"
"${TF_CMD[@]}" destroy -auto-approve -input=false -no-color \
  -var="endpoint_url=${ENDPOINT}" \
  -var="lambda_zip_path=${WORK_DIR}/lambda_payload.zip"

echo "==> Terraform E2E passed (10 services: IAM, S3, DynamoDB, SQS, SNS, EventBridge, Lambda, API Gateway v2, RDS, CloudFormation)"