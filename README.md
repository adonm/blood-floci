# blood-floci

A pure-[Blood](https://github.com/blood-lang/blood) local AWS emulator modeled on [Floci](https://github.com/floci-io/floci) (always-free, single-binary, zero JVM, zero C/FFI runtime dependencies).

## Architecture

`blood-floci` is organized into 14 capability-isolated Blood packages enforced by `bandage.toml`:

| Package | Namespace | Caps | Responsibility |
| --- | --- | --- | --- |
| `pkg/core` | `floci_core` | `[]` | Protocol classifier (JSON 1.0/1.1, AWS Query XML, REST-XML, REST-JSON, Smithy `rpc-v2-cbor`), SigV4/SigV2 parser, XML/JSON/Query codecs, ARN/caller context, RNG, hashing (`SHA-256`, `MD5`, `CRC32`) |
| `pkg/storage` | `floci_storage` | `[.Fs, .Clock]` | In-memory & crash-safe persistent storage backed by Blood's pure-Blood `kv.KvDb` LSM engine (checksummed WAL + SSTables) |
| `pkg/iam` | `floci_iam` | `[]` | STS (`GetCallerIdentity`, `AssumeRole`, `AssumeRoleWithWebIdentity/SAML`, `GetSessionToken`, `AssumeRoot`), IAM CRUD, pre-seeded AWS managed policies, and full IAM Policy Evaluation & Simulation engine |
| `pkg/s3` | `floci_s3` | `[]` | S3 REST-XML (path & virtual-hosted routing, `aws-chunked` streaming decode, byte-range `206`/`416`, `ETag` preconditions, versioning/delete markers, `ListObjectsV2`/`ListObjectVersions`, multipart uploads with composite ETags, CORS preflight, Bucket Notifications) |
| `pkg/sqs` | `floci_sqs` | `[]` | Dual-protocol SQS (AWS JSON 1.0 + AWS Query XML), exact binary `MD5OfMessageAttributes`, FIFO deduplication & per-group ordering, visibility timeout, delay, DLQ auto-redrive, batch ops |
| `pkg/sns` | `floci_sns` | `[]` | SNS topics/subscriptions (standard & `.fifo`), full `FilterPolicy` engine (`MessageAttributes` & `MessageBody`), `RawMessageDelivery` vs JSON envelope, `PublishBatch` |
| `pkg/dynamodb` | `floci_dynamodb` | `[]` | DynamoDB + DynamoDB Streams, full `AttributeValue` model, expression parser/evaluator (`Condition`, `Filter`, `KeyCondition`, `Update`, `Projection`), GSI/LSI queries, pagination, atomic two-phase `TransactWriteItems` |
| `pkg/kms` | `floci_kms` | `[]` | Real `std.crypto` AES-256-GCM (AAD-bound `EncryptionContext`), HMAC-SHA256/384/512, Ed25519 signing/verification, data keys, aliases, grants, scheduled deletion |
| `pkg/ssm` | `floci_ssm` | `[]` | SSM Parameter Store (`String`, `StringList`, `SecureString`), version/label selectors, `regex` `AllowedPattern`, recursive path queries, cross-service `/aws/reference/secretsmanager/*` |
| `pkg/secretsmanager` | `floci_secretsmanager` | `[]` | Secrets Manager (`AWSCURRENT`/`AWSPREVIOUS` rotation stages, recovery window & restore, `GetRandomPassword`, `BatchGetSecretValue`, resource policies) |
| `pkg/cloudwatch` | `floci_cloudwatch` | `[]` | CloudWatch Logs (groups, streams, filter patterns, MetricFilters, SubscriptionFilters, Logs Insights) + CloudWatch Metrics over both AWS Query XML and Smithy `rpc-v2-cbor` |
| `pkg/eventbridge` | `floci_eventbridge` | `[]` | EventBridge buses, rules, targets, archives, full content-based event pattern matcher (`prefix`, `suffix`, `wildcard`, `anything-but`, `numeric`, `exists`, `$or`), and `InputTransformer` |
| `pkg/lambda` | `floci_lambda` | `[.Fs, .Process, .Clock, .Random, .Net]` | Lambda REST-JSON CRUD, versions, aliases, layers, function URLs, ESMs, real pure-Blood `zip.Archive` extraction + local Python 3 / Node.js / `provided` bootstrap runner, plus a pure-Blood Docker Engine HTTP/1.1 AF_UNIX/TCP client |
| `pkg/gateway` | `floci_gateway` | host I/O | Unified cross-service orchestrator, pure-Blood P-256 Local Root CA + TLS 1.3 server (`pkg/http` + `pkg/tls`), Floci/LocalStack control plane (`/_floci/*`, `/_localstack/*`, `/health`), and CLI entrypoint |

## Quick Start

```bash
# Build the standalone native binary
blood build pkg/gateway -o build/blood-floci

# Run on default port 4566 (plain HTTP, in-memory)
./build/blood-floci

# Run with crash-safe KvDb WAL persistence and TLS 1.3 local CA
./build/blood-floci --port 4566 --storage wal --data-dir ./data --tls

# Run with IAM policy enforcement enabled
./build/blood-floci --iam-enforcement
```

### Control-Plane Endpoints
- `GET /health`, `GET /_floci/health`, `GET /_localstack/health` — live Tier 1 service status
- `GET /_floci/info`, `GET /_localstack/info` — Floci Console Contract v2 manifest
- `GET /_floci/ca.pem` — pure-Blood P-256 Local Root CA certificate
- `GET /_floci/tls-cert` — active TLS CA PEM (200 when `--tls` is enabled, JSON 404 otherwise)
- `POST /_floci/state/reset`, `POST /_localstack/state/reset` — reset all live and persisted state

## Development & Verification

```bash
# Fast pure-suite VM tests (all 11 caps:[] packages)
BLOOD_TEST_VM=1 blood test pkg/core pkg/iam pkg/s3 pkg/sqs pkg/sns pkg/dynamodb pkg/kms pkg/ssm pkg/secretsmanager pkg/cloudwatch pkg/eventbridge

# Native I/O & integration tests (KvDb WAL, real Python/Node Lambda, Docker AF_UNIX, cross-service gateway)
blood test --engine native pkg/storage pkg/lambda pkg/gateway

# Full static verification
blood check --all-errors
blood lint
bandage
```