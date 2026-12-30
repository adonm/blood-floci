<p align="center">
  <img src="assets/logo.svg" width="88" height="88" alt="blood-floci logo" />
</p>

<h1 align="center">blood-floci</h1>

<p align="center">
  A pure-<a href="https://github.com/anomalyco/blood">Blood</a> drop-in local AWS cloud emulator modeled on <a href="https://github.com/floci-io/floci">Floci</a>.<br />
  <strong>19 MiB</strong> single native binary · <strong>17 ms</strong> cold start · <strong>38 MiB</strong> peak RAM · <strong>152</strong> AWS services · embedded <strong>MQTT 3.1.1 / 5.0</strong> · zero JVM · zero C/FFI.
</p>

<p align="center">
  <a href="https://github.com/adonm/blood-floci/releases/latest"><img src="https://img.shields.io/github/v/release/adonm/blood-floci?label=release&color=e11d48" alt="Latest Release" /></a>
  <a href="https://github.com/adonm/blood-floci/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/adonm/blood-floci/ci.yml?branch=main&label=CI" alt="CI Status" /></a>
  <a href="https://github.com/adonm/blood-floci/actions/workflows/release.yml"><img src="https://img.shields.io/github/actions/workflow/status/adonm/blood-floci/release.yml?label=release%20build" alt="Release Build" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0" /></a>
  <img src="https://img.shields.io/badge/blood-0.0.26-10b981" alt="Blood 0.0.26" />
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#compatibility">Compatibility</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#development">Development</a>
</p>

---

## Install

Prebuilt binaries ship for `linux-x86_64`, `linux-arm64`, and `macos-arm64` (~8.6 MiB tarball) with `SHA256SUMS.txt` and Sigstore provenance attestations.

### mise (recommended)

```sh
mise use -g github:adonm/blood-floci
```

Or pin in your project's `mise.toml`:

```toml
[tools]
"github:adonm/blood-floci" = "0.1.0"
```

### curl (Linux & macOS)

```sh
curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh
```

Optional flags:

```sh
# Pin a specific version
curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | BLOOD_FLOCI_VERSION=v0.1.0 sh

# Also create a `floci-aws` drop-in symlink
curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh -s -- --alias-floci

# Uninstall
curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh -s -- uninstall
```

### Container (Drop-In for Floci / LocalStack)

Swap the image in `compose.yaml` — ports, `FLOCI_*` env vars, LocalStack env vars, and `/_floci/*` / `/_localstack/*` endpoints all match:

```yaml
services:
  floci:
    image: ghcr.io/adonm/blood-floci:latest # or :minimal (~45 MiB, no Python)
    ports:
      - "4566:4566" # AWS HTTP / TLS
      - "1883:1883" # IoT MQTT 3.1.1 / 5.0
```

## Quick Start

Start the emulator (listens on `:4566` HTTP and `:1883` MQTT with all 152 services enabled):

```sh
blood-floci
```

In another shell, export local AWS env vars and run any AWS CLI, SDK, Terraform, or CDK command:

```sh
eval "$(blood-floci env)"

aws s3 mb s3://demo-bucket
aws sqs create-queue --queue-name demo-queue
aws dynamodb create-table \
  --table-name items \
  --attribute-definitions AttributeName=pk,AttributeType=S \
  --key-schema AttributeName=pk,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST
```

Persistent crash-safe storage (pure-Blood `KvDb` LSM WAL), native TLS 1.3, and IAM enforcement:

```sh
blood-floci --storage persistent --data-dir ./floci-data --tls --iam-enforcement
```

## Benchmarks

<p align="center">
  <img src="assets/benchmarks.svg" alt="blood-floci vs Upstream Floci v2.7.0 Benchmarks" width="960" />
</p>

Measured on the same Linux x86-64 host (`benchmarks/bench_vs_floci.py --ops 400 --concurrency 4 --cold-runs 5`, in-memory storage, `boto3`) against the official upstream Quarkus GraalVM native binary (`floci-aws-linux-amd64` v2.7.0).

<details>
<summary>Full benchmark tables &amp; core Blood microbenchmarks (<code>blood bench -O3</code>)</summary>

| Metric | `blood-floci` | Upstream Floci v2.7.0 | Delta |
| --- | ---: | ---: | ---: |
| Binary size | **18.72 MiB** | 393.63 MiB | **21.0× smaller** |
| Cold start (median of 5) | **17.43 ms** | 74.92 ms | **4.3× faster** |
| Idle RSS | **30.66 MiB** | 196.56 MiB | **6.4× less RAM** |
| Peak RSS (VmHWM under load) | **37.51 MiB** | 261.59 MiB | **7.0× less RAM** |
| DynamoDB `GetItem` (4t) | **2,311.9 ops/s** (p50 1.64 ms) | 2,153.2 ops/s (p50 1.77 ms) | **+7.4%** |
| DynamoDB `PutItem` (4t) | **2,089.9 ops/s** (p50 1.81 ms) | 2,044.3 ops/s (p50 1.74 ms) | **+2.2%** |
| SQS `Send+Receive` (4t) | **1,201.9 ops/s** (p50 3.20 ms) | 1,140.2 ops/s (p50 3.40 ms) | **+5.4%** |
| S3 `PutObject` 1 KiB (4t) | **1,433.4 ops/s** (p50 2.75 ms) | 1,435.2 ops/s (p50 2.60 ms) | **parity** |
| S3 `GetObject` 1 KiB (4t) | **1,593.1 ops/s** (p50 2.21 ms) | 1,681.0 ops/s (p50 2.05 ms) | **0.95×** |
| MQTT 3.1.1 Pub/Sub RTT | **42,710.4 msg/s** (p50 **21 µs**, p99 **34 µs**) | — | native broker |

| Core Microbenchmark (`blood bench -O3`) | Median | p95 | Peak RSS |
| --- | ---: | ---: | ---: |
| `floci_platform.bench_mqtt_topic_match` | **61.96 ns/iter** | 62.64 ns/iter | 2.1 MiB |
| `floci_platform.bench_mqtt_encode_publish` | **70.06 ns/iter** | 76.90 ns/iter | 2.1 MiB |
| `floci_core.bench_parse_sigv4_header` | **225.6 ns/iter** | 227.0 ns/iter | 2.1 MiB |
| `floci_core.bench_claim_protocol_dynamodb` | **375.2 ns/iter** | 378.2 ns/iter | 2.2 MiB |
| `floci_core.bench_json_cbor_roundtrip` | **448.1 ns/iter** | 449.1 ns/iter | 2.1 MiB |

</details>

## Compatibility

Verified against upstream [floci-io/floci](https://github.com/floci-io/floci) `compatibility-tests/`:

| Suite | Result | Coverage Notes |
| --- | --- | --- |
| **Python (`sdk-test-python`)** | **718 / 718 (100%)** | Full suite including all 14 live MQTT 3.1.1/5.0, Shadow, QoS 1 offline queue & LWT tests |
| **Python IAM & Legacy** | **8 / 8 (100%)** | 4/4 IAM enforcement (`--iam-enforcement`) + 4/4 legacy `DynamoDB_20111205` wire protocol |
| **Go (`sdk-test-go`)** | **33 / 34 suites (97.1%)** | Non-RDS suites incl. `TestIoT` (13/13), `TestS3*` (8/8), `TestGlue` (CBOR), `TestCognito*`, `TestLambda*`, `TestPipes`; remaining: HTTP/2 `SubscribeToShard` & backing-Postgres RDS |
| **Node.js (`sdk-test-node`)** | **33 / 37 files (93.7% tests)** | 459/490 executed — 100% of HTTP/1.1 & `--tls` suites pass (DynamoDB conformance 17/17, Cognito RS256/JWKS/OAuth2, APIGW v1 authorizers, CloudWatch, S3/S3Tables, Lambda); remaining: WebSocket data plane (3) & HTTP/2 Kinesis (1) |
| **Java (`sdk-test-java`)** | **490 / 490 classes run** | 0 crashes; baseline 1,096/2,971 (100% ACM/S3Vectors/SageMaker, 96% Scheduler, 93% Pipes, 87% SecretsManager, 85% SQS) plus universal `iso8601` timestamp, `AppSync.apiId`, and SESv2 `SigningHostedZone` fixes |
| **Blood Workspace** | **240 / 240 (100%)** | 210 pure VM tests (`BLOOD_TEST_VM=1`) + 30 native I/O tests; `blood check`, `blood lint` (0 warnings), `bandage audit` (0 errors) |

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="blood-floci Capability-Isolated Architecture" width="960" />
</p>

23 packages enforced by [bandage.toml](bandage.toml) separate pure service logic (`caps: []`, runnable on Blood's fast VM test lane) from I/O boundaries (`pkg/gateway`, `pkg/storage`, `pkg/lambda`).

<details>
<summary>All 23 packages &amp; capabilities</summary>

| Package | Caps | Responsibility |
| --- | --- | --- |
| `pkg/core` | `[]` | 6-protocol classifier (JSON 1.0/1.1, Query XML, REST-XML, REST-JSON, Smithy `rpc-v2-cbor`), JSON↔CBOR bridge, SigV4/SigV2, XML/JSON/Query codecs, SHA-256/MD5/CRC32 |
| `pkg/iam` | `[]` | STS (`GetCallerIdentity`, `AssumeRole*`, `GetSessionToken`), IAM CRUD, pre-seeded AWS managed policies, Policy Evaluation & Simulation |
| `pkg/s3` | `[]` | Path & virtual-hosted routing, `aws-chunked`, byte ranges, ETags, versioning/delete markers, multipart uploads + checksums, CORS, Bucket Notifications |
| `pkg/sqs` | `[]` | Dual-protocol (JSON 1.0 + Query XML), binary `MD5OfMessageAttributes`, FIFO dedup/ordering, visibility timeout, delay, DLQ redrive |
| `pkg/sns` | `[]` | Topics/subscriptions (standard & `.fifo`), full `FilterPolicy` engine, `RawMessageDelivery` vs JSON envelope, `PublishBatch` |
| `pkg/dynamodb` | `[]` | DynamoDB + legacy `20111205` + Streams, full expression parser/evaluator + reserved-word validation, GSI/LSI, parallel Scan, two-phase `TransactWriteItems` |
| `pkg/kms` | `[]` | `std.crypto` AES-256-GCM (AAD `EncryptionContext`), HMAC, pure-Blood RSA-2048/3072/4096, ECDSA P-256/P-384/secp256k1, Ed25519, External Key Store / ESD |
| `pkg/ssm` | `[]` | Parameter Store (`String`, `StringList`, `SecureString`), versions/labels, regex `AllowedPattern`, `/aws/reference/secretsmanager/*` |
| `pkg/secretsmanager` | `[]` | Lifecycle, staging labels (`AWSCURRENT`/`AWSPREVIOUS`), soft-delete/restore, `GetRandomPassword`, `BatchGetSecretValue`, resource policies |
| `pkg/cloudwatch` | `[]` | Metrics (Query XML, JSON 1.0, Smithy CBOR) + Logs (`LogGroups`, `LogStreams`, `FilterLogEvents`, `MetricFilters`, `SubscriptionFilters`), alarms, dashboards |
| `pkg/eventbridge` | `[]` | Buses, rules, pattern matcher (`prefix`/`suffix`/`numeric`/`exists`/`anything-but`/`cidr`), input transformers, Scheduler, EventBridge Pipes |
| `pkg/cognito` | `[]` | User & Identity Pools, pure-Blood RSA-2048 RS256 JWTs, JWKS & OIDC discovery, `/oauth2/token`, federated IDPs, MFA, SES verification codes |
| `pkg/streaming` | `[]` | Kinesis Data Streams (shards, iterators, `PutRecord`/`PutRecords`, `GetRecords`, fan-out consumers), Firehose, Kinesis Analytics v2 |
| `pkg/stepfunctions` | `[]` | STANDARD & EXPRESS state machines, ASL executor (`Pass`, `Task`, `Choice`, `Wait`, `Parallel`, `Map`, `Succeed`, `Fail`, `Retry`/`Catch`, JSONPath & JSONata) |
| `pkg/cloudformation` | `[]` | YAML/JSON template parser, intrinsics (`Ref`, `Fn::GetAtt`, `Fn::Sub`, `Fn::Join`, `Fn::If`, `Fn::FindInMap`, `Fn::ImportValue`), change sets, stack sets |
| `pkg/apigateway` | `[]` | REST v1 (stages, deployments, models, API keys, `MOCK`/`AWS_PROXY`/`AWS`/`HTTP`, `REQUEST`/`TOKEN` Lambda authorizers) + HTTP/WebSocket v2 |
| `pkg/ec2` | `[]` | VPCs, subnets, route tables, SGs, IGWs/NATs, instances, AMIs, EBS, ENIs, launch templates, Auto Scaling, ELBv2, ECR, ECS, EKS |
| `pkg/edge` | `[]` | ACM (X.509 issue/import/export), Route 53 & Resolver, CloudFront & KeyValueStore, SES v1 (Query XML) + SES v2 (REST-JSON) |
| `pkg/platform` | `[]` | IoT Core + Data Plane (things, certs, policies, shadows, retained msgs, topic rules), S3 Tables, S3 Vectors, Glue, Resource Groups, SageMaker, MQTT codec |
| `pkg/universal` | `[]` | Botocore-compiled universal engine covering all **152 AWS services** and **10,186 operations** across all 6 wire protocols |
| `pkg/storage` | `[Fs, Clock]` | In-memory & crash-safe persistent storage backed by pure-Blood `kv.KvDb` LSM WAL |
| `pkg/lambda` | `[Fs, Process, Clock, Random, Net]` | ZIP extraction, native process runner (Python, Node.js, shell/custom) & optional Docker/Podman runner, Runtime API, async destinations |
| `pkg/gateway` | `[Fs, Net, Process, Clock, Random, Env, Stdio]` | HTTP/1.1 + native TLS 1.3 server, live TCP MQTT 3.1.1/5.0 broker with WAL persistence, IAM enforcement, cross-service orchestrator, control plane |

</details>

## Configuration

Precedence: **CLI flags** > **`FLOCI_*` env vars** > **LocalStack env vars** (`EDGE_PORT`, `DEFAULT_REGION`, `SERVICES`, `PERSISTENCE`) > defaults.

| Flag | Env Var | Default | Description |
| --- | --- | --- | --- |
| `-p, --port` | `FLOCI_PORT` / `EDGE_PORT` | `4566` | AWS HTTP/TLS listen port |
| `--mqtt-port` | `FLOCI_MQTT_PORT` | `1883` | IoT MQTT 3.1.1/5.0 broker port (`0` disables) |
| `--host` | `FLOCI_HOST` / `FLOCI_HOSTNAME` | `0.0.0.0` | Bind address |
| `--base-url` | `FLOCI_BASE_URL` | `http://localhost:4566` | Public endpoint URL |
| `--region` | `FLOCI_DEFAULT_REGION` | `us-east-1` | Default AWS region |
| `--account-id` | `FLOCI_DEFAULT_ACCOUNT_ID` | `000000000000` | Default 12-digit account ID |
| `--storage` | `FLOCI_STORAGE_MODE` | `memory` | `memory` \| `persistent` \| `hybrid` \| `wal` |
| `--data-dir` | `FLOCI_STORAGE_PERSISTENT_PATH` | `./floci-data` | KvDb WAL directory |
| `--services` | `FLOCI_SERVICES` | all 152 | Comma-separated service allowlist |
| `--lambda-executor` | `FLOCI_LAMBDA_EXECUTOR` | `process` | `process` \| `docker` \| `mock` |
| `--tls` | `FLOCI_TLS_ENABLED` | `false` | Enable HTTPS TLS 1.3 with pure-Blood local CA |
| `--iam-enforcement` | `FLOCI_IAM_ENFORCEMENT` | `false` | Enforce IAM policies (alias: `--iam-enforce`) |

**Control plane:** `GET /_floci/health` · `GET /_floci/info` · `GET /_floci/ca.pem` · `POST /_floci/state/reset` · `GET|DELETE /_aws/ses` · `GET /_floci/ses/messages` · `GET /_floci/iam/audit` (`/_localstack/*` aliases supported).

## Development

Requires [Blood `0.0.26`](https://github.com/anomalyco/blood) (auto-installed via [mise.toml](mise.toml)):

```sh
mise run check   # blood check --all-errors
mise run lint    # blood lint (0 warnings/errors)
mise run audit   # bandage audit (0 errors)
mise run test    # 210 pure VM tests + 30 native I/O tests
mise run build   # build/blood-floci (~19 MiB)
mise run oci     # build OCI image with bpack (no Docker daemon)
```

## License

[Apache-2.0](LICENSE)