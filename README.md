# blood-floci

A pure-[Blood](https://github.com/anomalyco/blood) local AWS emulator modeled on [Floci](https://github.com/floci-io/floci): single ~19 MiB native binary, ~17 ms cold start, ~38 MiB peak RAM, zero JVM, zero C/FFI runtime dependencies, and an embedded native MQTT 3.1.1/5.0 broker.

## Architecture

`blood-floci` is organized into **23 capability-isolated Blood packages** enforced by [bandage.toml](bandage.toml) (20 pure `caps: []` packages runnable on Blood's fast VM lane, plus 3 I/O packages):

| Package | Namespace | Caps | Responsibility |
| --- | --- | --- | --- |
| `pkg/core` | `floci_core` | `[]` | Protocol classifier (JSON 1.0/1.1, AWS Query XML, REST-XML, REST-JSON, Smithy `rpc-v2-cbor`), JSON↔CBOR bridge, SigV4/SigV2 parser, XML/JSON/Query codecs, ARN/caller context, RNG, SHA-256/MD5/CRC32, `@budget` guards & `blood bench` |
| `pkg/storage` | `floci_storage` | `[.Fs, .Clock]` | In-memory & crash-safe persistent storage backed by Blood's pure-Blood `kv.KvDb` LSM engine (checksummed WAL + SSTables) |
| `pkg/iam` | `floci_iam` | `[]` | STS (`GetCallerIdentity`, `AssumeRole`, `AssumeRoleWithWebIdentity/SAML`, `GetSessionToken`, `AssumeRoot`), IAM CRUD, pre-seeded AWS managed policies, and full IAM Policy Evaluation & Simulation engine |
| `pkg/s3` | `floci_s3` | `[]` | S3 REST-XML (path & virtual-hosted routing, `aws-chunked` streaming decode, byte-range `206`/`416`, `ETag` preconditions, versioning/delete markers, `ListObjectsV2`/`ListObjectVersions`, `GetObjectAttributes`, multipart uploads & checksums, CORS, Bucket Notifications) |
| `pkg/sqs` | `floci_sqs` | `[]` | Dual-protocol SQS (AWS JSON 1.0 + AWS Query XML), exact binary `MD5OfMessageAttributes`, FIFO deduplication & per-group ordering, visibility timeout, delay, DLQ auto-redrive, batch ops |
| `pkg/sns` | `floci_sns` | `[]` | SNS topics/subscriptions (standard & `.fifo`), full `FilterPolicy` engine (`MessageAttributes` & `MessageBody`), `RawMessageDelivery` vs JSON envelope, `PublishBatch` |
| `pkg/dynamodb` | `floci_dynamodb` | `[]` | DynamoDB + legacy `DynamoDB_20111205` + DynamoDB Streams, full `AttributeValue` model, expression parser/evaluator (`Condition`, `Filter`, `KeyCondition`, `Update`, `Projection`) with full AWS reserved-word validation, GSI/LSI queries, `ItemCollectionMetrics`, parallel Scan, atomic idempotent two-phase `TransactWriteItems` |
| `pkg/kms` | `floci_kms` | `[]` | Real `std.crypto` AES-256-GCM (AAD-bound `EncryptionContext`), HMAC-SHA256/384/512, pure-Blood RSA-2048/3072/4096 & ECDSA P-256/P-384/secp256k1 & Ed25519 sign/verify, External Key Store / ESD, data keys, aliases, grants, scheduled deletion |
| `pkg/ssm` | `floci_ssm` | `[]` | SSM Parameter Store (`String`, `StringList`, `SecureString`), version/label selectors, `regex` `AllowedPattern`, recursive path queries, cross-service `/aws/reference/secretsmanager/*` |
| `pkg/secretsmanager` | `floci_secretsmanager` | `[]` | Secrets lifecycle, version staging (`AWSCURRENT`/`AWSPREVIOUS`/custom labels), soft-delete & restore, `GetRandomPassword`, `BatchGetSecretValue`, resource policies, rotation metadata |
| `pkg/cloudwatch` | `floci_cloudwatch` | `[]` | CloudWatch Metrics (AWS Query XML, JSON 1.0, Smithy `rpc-v2-cbor`) + CloudWatch Logs (`LogGroups`, `LogStreams`, `FilterLogEvents`, `MetricFilters`, `SubscriptionFilters`, alarms, dashboards) |
| `pkg/eventbridge` | `floci_eventbridge` | `[]` | EventBridge buses, rules, event-pattern matcher (prefix/suffix/numeric/exists/anything-but/cidr), input transformers, targets, Scheduler (`CreateSchedule`), EventBridge Pipes |
| `pkg/cognito` | `floci_cognito` | `[]` | Cognito User Pools & Identity Pools, pure-Blood RSA-2048 RS256 JWT minting/verification, RSA JWKS & OpenID Connect discovery, `GetTokensFromRefreshToken`, `/oauth2/token` (`client_credentials`), Federated IDP CRUD, MFA config, PasswordPolicy, verification code SES delivery |
| `pkg/streaming` | `floci_streaming` | `[]` | Kinesis Data Streams (shards, iterators, `PutRecord`/`PutRecords`, `GetRecords`, enhanced fan-out consumers), Firehose delivery streams, Kinesis Analytics v2 |
| `pkg/stepfunctions` | `floci_stepfunctions` | `[]` | Step Functions state machines (STANDARD & EXPRESS), ASL execution engine (`Pass`, `Task`, `Choice`, `Wait`, `Parallel`, `Map`, `Succeed`, `Fail`, `Retry`/`Catch`, JSONPath & JSONata) |
| `pkg/cloudformation` | `floci_cloudformation` | `[]` | CloudFormation YAML/JSON template parser, intrinsic functions (`Ref`, `Fn::GetAtt`, `Fn::Sub`, `Fn::Join`, `Fn::If`, `Fn::FindInMap`, `Fn::ImportValue`), dependency graph, change sets, stack sets, drift/export tracking |
| `pkg/apigateway` | `floci_apigateway` | `[]` | API Gateway REST v1 (resources, methods, stages, deployments, models, validators, API keys, usage plans, `MOCK`/`AWS_PROXY`/`AWS`/`HTTP` integrations, `REQUEST`/`TOKEN` Lambda authorizers) + HTTP/WebSocket API Gateway v2 |
| `pkg/ec2` | `floci_ec2` | `[]` | EC2 VPCs, subnets, route tables, security groups, IGWs/NATs, instances, AMIs, EBS volumes/snapshots, ENIs, key pairs, launch templates, tags, Auto Scaling, ELBv2, ECR, ECS, EKS |
| `pkg/edge` | `floci_edge` | `[]` | ACM (X.509 cert issuance/import/export), Route 53 & Route 53 Resolver, CloudFront & CloudFront KeyValueStore, SES v1 (Query XML) + SES v2 (REST-JSON) with template rendering & `/_aws/ses` + `/_floci/ses/messages` capture |
| `pkg/platform` | `floci_platform` | `[]` | IoT Core + IoT Data Plane (things, certificates, `RegisterCertificateWithoutCA`, policies, domain configs, shadows, retained messages, topic rules with SQS/S3/Kinesis/DynamoDBv2 actions), S3 Tables, S3 Vectors, Glue, Resource Groups, SageMaker, MQTT 3.1.1/5.0 codec & wildcard matcher |
| `pkg/universal` | `floci_universal` | `[]` | Botocore-compiled universal engine covering all **152 AWS services** and **10,186 operations** across all 6 AWS wire protocols with exact botocore `timestampFormat` (`iso8601` vs `unixTimestamp`) |
| `pkg/lambda` | `floci_lambda` | `[.Fs, .Process, .Clock, .Random, .Net]` | Function/version/alias/layer/ESM/URL lifecycle, ZIP extraction, native process execution (Python, Node.js, shell/custom) & Docker/Podman container runner, Runtime API, async destinations |
| `pkg/gateway` | `floci_gateway` | `[.Fs, .Net, .Process, .Clock, .Random, .Env, .Stdio]` | HTTP/1.1 + native TLS 1.3 (`--tls`) server, embedded live TCP **MQTT 3.1.1/5.0 broker** with WAL persistence (`_snap/mqtt`), IAM enforcement middleware, cross-service orchestrator, `/_floci/*` & `/_aws/ses` control plane |

## Benchmarks vs. Upstream Floci v2.7.0

Measured on the same Linux x86-64 host (`benchmarks/bench_vs_floci.py --ops 400 --concurrency 4 --cold-runs 5`, in-memory storage, `boto3` client) comparing `blood-floci` (`blood build pkg/gateway`) against the official upstream Quarkus GraalVM native binary (`floci-aws-linux-amd64` v2.7.0):

| Metric | `blood-floci` (Pure Blood) | Upstream Floci v2.7.0 (GraalVM Native) | Delta |
| --- | ---: | ---: | ---: |
| **Binary Size** | **18.72 MiB** | 393.63 MiB | **21.0× smaller** |
| **Cold Start (median of 5)** | **17.43 ms** | 74.92 ms | **4.3× faster** |
| **Idle RSS** | **30.66 MiB** | 196.56 MiB | **6.4× less RAM** |
| **Peak RSS (VmHWM under load)** | **37.51 MiB** | 261.59 MiB | **7.0× less RAM** |
| **DynamoDB `PutItem`** (4 threads) | **2,089.9 ops/s** (p50 1.81 ms) | 2,044.3 ops/s (p50 1.74 ms) | **+2.2%** |
| **DynamoDB `GetItem`** (4 threads) | **2,311.9 ops/s** (p50 1.64 ms) | 2,153.2 ops/s (p50 1.77 ms) | **+7.4%** |
| **SQS `Send+Receive`** (4 threads) | **1,201.9 ops/s** (p50 3.20 ms) | 1,140.2 ops/s (p50 3.40 ms) | **+5.4%** |
| **S3 `PutObject` 1 KiB** (4 threads) | **1,433.4 ops/s** (p50 2.75 ms) | 1,435.2 ops/s (p50 2.60 ms) | **parity** |
| **S3 `GetObject` 1 KiB** (4 threads) | **1,593.1 ops/s** (p50 2.21 ms) | 1,681.0 ops/s (p50 2.05 ms) | **0.95×** |
| **MQTT 3.1.1 Pub/Sub RTT** | **42,710.4 msg/s** (p50 **21 µs**, p99 **34 µs**) | — | native broker |

### Core Blood Microbenchmarks (`blood bench`, `-O3`)

| Benchmark | Median | p95 | Peak RSS |
| --- | ---: | ---: | ---: |
| `floci_platform.bench_mqtt_topic_match` | **61.96 ns/iter** | 62.64 ns/iter | 2.1 MiB |
| `floci_platform.bench_mqtt_encode_publish` | **70.06 ns/iter** | 76.90 ns/iter | 2.1 MiB |
| `floci_core.bench_parse_sigv4_header` | **225.6 ns/iter** | 227.0 ns/iter | 2.1 MiB |
| `floci_core.bench_claim_protocol_dynamodb` | **375.2 ns/iter** | 378.2 ns/iter | 2.2 MiB |
| `floci_core.bench_json_cbor_roundtrip` | **448.1 ns/iter** | 449.1 ns/iter | 2.1 MiB |

## Compatibility Test Results (Floci Upstream Suites)

Verified directly against upstream [floci-io/floci](https://github.com/floci-io/floci) `compatibility-tests/`:

| Suite | Result | Notes |
| --- | --- | --- |
| **Python (`sdk-test-python`)** | **718 / 718 passed (100%)** | Including all 14 `test_iot.py` MQTT 3.1.1/5.0, Shadow, QoS 1 offline queue & LWT tests |
| **Python IAM (`sdk-test-python/iam`)** | **4 / 4 passed (100%)** | With `--iam-enforce` enabled |
| **Python Legacy (`sdk-test-python/legacy`)** | **4 / 4 passed (100%)** | Legacy `DynamoDB_20111205` wire protocol |
| **Go (`sdk-test-go`)** | **33 / 34 non-RDS top-level suites passed (97.1%)** | Including `TestIoT` (13/13), `TestS3*` (8/8), `TestACM*` (4/4), `TestLambda*` (3/3), `TestCognito*` (2/2), `TestGlue` (CBOR), `TestPipes`; only `TestKinesis/SubscribeToShard` (HTTP/2 event stream) and backing-Postgres RDS tests remain |
| **Node.js (`sdk-test-node`)** | **33 / 37 test files, 459 / 490 executed tests (93.7%)** | 100% of HTTP/1.1 REST/JSON/XML/CBOR & `--tls` suites pass (incl. all 17 `dynamodb-conformance`, `cognito-jwks-and-tokens`, `apigateway` v1 authorizers, `s3`, `s3tables`, all 5 `lambda*`, `tls`); remaining 4 files require WebSocket data-plane upgrade or HTTP/2 Kinesis |
| **Java (`sdk-test-java`)** | **490 / 490 classes executed, 0 server crashes** | Baseline 1,096/2,971 executed (36.9%, 100% on ACM/S3Vectors/SageMaker, 96.4% Scheduler, 92.9% Pipes, 87.0% SecretsManager, 84.8% SQS), with subsequent fixes landed for `AppSync.apiId`, botocore `iso8601` timestamps across all 152 services, Cognito RS256/OAuth2, DynamoDB conformance, and SESv2 `SigningHostedZone` |
| **Blood Workspace Tests** | **239 / 239 passed (100%)** | 210 pure VM tests (`BLOOD_TEST_VM=1`) + 29 native I/O integration tests; `blood check`, `blood lint` (0 warnings/errors), `bandage audit` (0 errors) |

## Quick Start

### Build & Run Locally

```bash
# Type-check, lint, audit, and test all 23 packages
blood check --all-errors
blood lint
bandage audit
BLOOD_TEST_VM=1 blood test pkg/core pkg/iam pkg/s3 pkg/sqs pkg/sns pkg/dynamodb \
  pkg/ssm pkg/secretsmanager pkg/kms pkg/cloudwatch pkg/eventbridge pkg/cognito \
  pkg/streaming pkg/stepfunctions pkg/cloudformation pkg/apigateway pkg/ec2 \
  pkg/edge pkg/platform pkg/universal
blood test --engine native pkg/storage pkg/lambda pkg/gateway

# Build release binary (~19 MiB)
blood build pkg/gateway -o build/blood-floci

# Run emulator (HTTP on :4566, MQTT 3.1.1/5.0 on :1883)
./build/blood-floci --host 127.0.0.1 --port 4566 --mqtt-port 1883 --storage memory

# Persistent KvDb WAL mode + TLS 1.3 + IAM enforcement
./build/blood-floci --storage persistent --data-dir ./floci-data --tls --iam-enforce
```

Or use [mise.toml](mise.toml) tasks: `mise run check`, `mise run lint`, `mise run audit`, `mise run test`, `mise run build`, `mise run bench`.

### Build OCI Container Images with `bpack` (No Docker Daemon)

```bash
blood build pkg/gateway -o build/blood-floci

# Minimal image (~45.5 MiB compressed OCI archive on debian:bookworm-slim)
bpack build --target minimal -t blood-floci:minimal -o type=oci,dest=build/blood-floci-minimal.tar .

# Runtime image (~61.7 MiB compressed OCI archive with python3 for local Lambda)
bpack build -t blood-floci:local -o type=oci,dest=build/blood-floci-runtime.tar .
```

### Control Plane Endpoints

- `GET /_floci/health` — JSON health status & enabled service list
- `GET /_floci/info` — emulator metadata (`implementation: "blood-floci"`)
- `POST /_floci/state/reset` — reset all in-memory + persistent service & MQTT broker state
- `GET /_floci/ses/messages` & `GET|DELETE /_aws/ses` — inspect or clear captured SES & Cognito verification emails
- `GET /_floci/iam/audit` — inspect IAM policy evaluation decisions