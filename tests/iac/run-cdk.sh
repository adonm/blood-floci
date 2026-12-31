#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CDK_DIR="${ROOT_DIR}/tests/iac/cdk"
BIN="${FLOCI_BIN:-${ROOT_DIR}/build/blood-floci}"
PORT="${FLOCI_CDK_PORT:-14571}"
ENDPOINT="http://127.0.0.1:${PORT}"

if [[ ! -x "${BIN}" ]]; then
  echo "error: blood-floci binary not found at ${BIN}; run 'mise run build' first" >&2
  exit 1
fi

WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp/opencode}/floci-cdk-e2e.XXXXXX")"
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

echo "==> 1. CDK Bootstrap (CDKToolkit via CreateChangeSet + ExecuteChangeSet)"
aws cloudformation create-change-set \
  --stack-name CDKToolkit \
  --change-set-name cdk-bootstrap-init \
  --change-set-type CREATE \
  --capabilities CAPABILITY_NAMED_IAM \
  --template-body "file://${CDK_DIR}/bootstrap-template.json" >/dev/null

aws cloudformation describe-change-set \
  --stack-name CDKToolkit \
  --change-set-name cdk-bootstrap-init \
  --query 'Status' --output text | grep -q 'CREATE_COMPLETE'

aws cloudformation execute-change-set \
  --stack-name CDKToolkit \
  --change-set-name cdk-bootstrap-init >/dev/null

aws cloudformation describe-stacks \
  --stack-name CDKToolkit \
  --query 'Stacks[0].StackStatus' --output text | grep -q 'CREATE_COMPLETE'

echo "==> 2. Verify CDK Bootstrap resources (SSM version, S3 staging bucket, IAM roles, ECR repo)"
aws ssm get-parameter \
  --name /cdk-bootstrap/hnb659fds/version \
  --query 'Parameter.Value' --output text | grep -qx '21'

STAGING_BUCKET="cdk-hnb659fds-assets-000000000000-us-east-1"
aws s3api head-bucket --bucket "${STAGING_BUCKET}"
aws iam get-role --role-name cdk-hnb659fds-deploy-role-000000000000-us-east-1 --query 'Role.RoleName' --output text | grep -qx 'cdk-hnb659fds-deploy-role-000000000000-us-east-1'
aws iam get-role --role-name cdk-hnb659fds-file-publishing-role-000000000000-us-east-1 --query 'Role.RoleName' --output text | grep -qx 'cdk-hnb659fds-file-publishing-role-000000000000-us-east-1'
aws iam get-role --role-name cdk-hnb659fds-cfn-exec-role-000000000000-us-east-1 --query 'Role.RoleName' --output text | grep -qx 'cdk-hnb659fds-cfn-exec-role-000000000000-us-east-1'
aws ecr describe-repositories --repository-names cdk-hnb659fds-container-assets-000000000000-us-east-1 --query 'repositories[0].repositoryName' --output text | grep -qx 'cdk-hnb659fds-container-assets-000000000000-us-east-1'

echo "==> 3. Upload CDK synthesized asset to S3 staging bucket"
python3 - <<'PY' "${WORK_DIR}/app-handler.zip"
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as zf:
    zf.writestr("index.js", "exports.handler = async () => ({ statusCode: 200, body: 'cdk-ok' });\n")
PY
aws s3 cp "${WORK_DIR}/app-handler.zip" "s3://${STAGING_BUCKET}/assets/app-handler.zip" >/dev/null
aws s3api head-object --bucket "${STAGING_BUCKET}" --key assets/app-handler.zip >/dev/null

echo "==> 4. Deploy CDK Application Stack via CloudFormation ChangeSet"
aws cloudformation create-change-set \
  --stack-name FlociCdkAppStack \
  --change-set-name cdk-deploy-v1 \
  --change-set-type CREATE \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameters ParameterKey=StageName,ParameterValue=v1 ParameterKey=AssetKey,ParameterValue=assets/app-handler.zip \
  --template-body "file://${CDK_DIR}/app-stack-template.json" >/dev/null

aws cloudformation execute-change-set \
  --stack-name FlociCdkAppStack \
  --change-set-name cdk-deploy-v1 >/dev/null

aws cloudformation describe-stacks \
  --stack-name FlociCdkAppStack \
  --query 'Stacks[0].StackStatus' --output text | grep -q 'CREATE_COMPLETE'

aws cloudformation list-stack-resources \
  --stack-name FlociCdkAppStack \
  --query 'length(StackResourceSummaries)' --output text | grep -qx '6'

aws s3api head-bucket --bucket floci-cdk-app-data-bucket
aws dynamodb describe-table --table-name floci-cdk-orders --query 'Table.TableName' --output text | grep -qx 'floci-cdk-orders'
aws sqs get-queue-url --queue-name floci-cdk-events-queue --query 'QueueUrl' --output text | grep -q 'floci-cdk-events-queue'
aws sns list-topics --query 'Topics[].TopicArn' --output text | grep -q 'floci-cdk-notifications'
aws iam get-role --role-name floci-cdk-service-role --query 'Role.RoleName' --output text | grep -qx 'floci-cdk-service-role'
aws ssm get-parameter --name /floci/cdk/app/release --query 'Parameter.Value' --output text | grep -qx 'v1:assets/app-handler.zip'

echo "==> 5. Update CDK Application Stack via UPDATE ChangeSet"
aws cloudformation create-change-set \
  --stack-name FlociCdkAppStack \
  --change-set-name cdk-deploy-v2 \
  --change-set-type UPDATE \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameters ParameterKey=StageName,ParameterValue=v2 ParameterKey=AssetKey,ParameterValue=assets/app-handler.zip \
  --template-body "file://${CDK_DIR}/app-stack-template.json" >/dev/null

aws cloudformation execute-change-set \
  --stack-name FlociCdkAppStack \
  --change-set-name cdk-deploy-v2 >/dev/null

aws ssm get-parameter --name /floci/cdk/app/release --query 'Parameter.Value' --output text | grep -qx 'v2:assets/app-handler.zip'

echo "==> 6. Destroy CDK Application Stack & CDKToolkit Bootstrap Stack"
aws s3 rm "s3://${STAGING_BUCKET}/assets/app-handler.zip" >/dev/null
aws cloudformation delete-stack --stack-name FlociCdkAppStack
aws cloudformation delete-stack --stack-name CDKToolkit

echo "==> CDK Bootstrap + Deploy + Update + Destroy E2E passed!"