[![BloodPkg](https://bloodpkg.org/badge/adonm/blood-floci.svg)](https://bloodpkg.org/pkg/adonm/blood-floci/)

<p align="center">
  <img src="assets/logo.svg" width="88" height="88" alt="blood-floci logo" />
</p>

<h1 align="center">blood-floci</h1>

<p align="center">
  A pure-<a href="https://github.com/anomalyco/blood">Blood</a> drop-in local AWS cloud emulator modeled on <a href="https://github.com/floci-io/floci">Floci</a>.<br />
  Single native binary · <strong>15 ms</strong> cold start · <strong>40 MiB</strong> peak RAM · <strong>152</strong> AWS services · embedded <strong>MQTT 3.1.1 / 5.0</strong> · live <strong>PostgreSQL v3 TLS 1.3</strong> · <strong>S3 Tables / Iceberg REST</strong> · opt-in <strong>Docker / Podman container backends</strong> (Lambda, RDS, ElastiCache, ECR, OpenSearch, MSK, MQ, ECS, Batch, CodeBuild, Athena) · zero JVM · zero C/FFI.
</p>

<p align="center">
  <a href="https://github.com/adonm/blood-floci/releases/latest"><img src="https://img.shields.io/github/v/release/adonm/blood-floci?label=release&color=e11d48" alt="Latest Release" /></a>
  <a href="https://github.com/adonm/blood-floci/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/adonm/blood-floci/ci.yml?branch=main&label=CI" alt="CI Status" /></a>
  <a href="https://github.com/adonm/blood-floci/actions/workflows/release.yml"><img src="https://img.shields.io/github/actions/workflow/status/adonm/blood-floci/release.yml?label=release%20build" alt="Release Build" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0" /></a>
  <img src="https://img.shields.io/badge/blood-0.0.28-10b981" alt="Blood 0.0.28" />
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#rds-aurora-postgresql--postgis">RDS &amp; PostGIS</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#compatibility">Compatibility</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#development">Development</a> ·
  <a href="docs/">Docs</a> ·
  <a href="ARCHITECTURE.md">ARCHITECTURE.md</a> ·
  <a href="ROADMAP.md">ROADMAP.md</a>
</p>

---

## Install

Prebuilt binaries ship for `linux-x86_64`, `linux-arm64`, and `macos-arm64` (~11.8 MiB tarball) with `SHA256SUMS.txt` and Sigstore provenance attestations. See [CHANGELOG.md](CHANGELOG.md) for release history.

### mise (recommended)

```sh
mise use -g github:adonm/blood-floci
```

Or pin in your project's `mise.toml`:

```toml
[tools]
"github:adonm/blood-floci" = "0.5.0"
```

### curl (Linux & macOS)

```sh
curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh
```

Optional flags:

```sh
# Pin a specific version
curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | BLOOD_FLOCI_VERSION=v0.5.0 sh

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
    image: ghcr.io/adonm/blood-floci:latest # or :minimal (~52 MiB, no Python)
    ports:
      - "4566:4566"           # AWS HTTP / TLS 1.3
      - "1883:1883"           # IoT MQTT 3.1.1 / 5.0
      - "7000-7010:7000-7010" # Optional RDS / Aurora PostgreSQL v3 TLS 1.3 listeners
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

## RDS, Aurora PostgreSQL & PostGIS

<p align="center">
  <img src="assets/rds-pg-architecture.svg" alt="Pure-Blood PostgreSQL v3 TLS 1.3 and Dual-Backend RDS Pipeline" width="960" />
</p>

Every PostgreSQL RDS DB instance or Aurora cluster exposes a live TCP + TLS 1.3 PostgreSQL v3 wire listener (`:7000–7099`) enforcing `rds.force_ssl`, SigV4 `rds-db` IAM auth tokens, `rds_iam` PAM rules, and AWS RDS Data API (`ExecuteStatement`, `BatchExecuteStatement`, ACID transactions):

- **Default (`--rds-backend bsqlite`):** Zero external dependencies, ~15 ms cold start, backed by embedded pure-Blood `bsqlite` with PG catalog emulation — ideal for fast CI & offline tests.
- **Live Docker / Podman PostgreSQL (`--rds-backend docker` or `auto`):** Spawns real PostgreSQL containers via pure-Blood `pkg/docker` (auto-detects rootless Podman `$XDG_RUNTIME_DIR/podman/podman.sock` and `/var/run/docker.sock`), authenticates with pure-Blood RFC 7677 SCRAM-SHA-256, and splices full-duplex TLS 1.3 traffic directly to Postgres — unlocking **PostGIS**, **declarative partitioning**, **logical replication**, real `pg_dump` snapshots, and deterministic `SIGTERM` container cleanup.

```sh
# Start with real PostGIS via local Docker or rootless Podman:
blood-floci --rds-backend docker --rds-postgres-image postgis/postgis:17-3.5

# Create an RDS PostgreSQL instance and connect over TLS 1.3 (verify-full):
eval "$(blood-floci env)"
curl -fsS http://localhost:4566/_floci/ca.pem -o /tmp/floci-ca.pem
aws rds create-db-instance \
  --db-instance-identifier geodb \
  --db-instance-class db.t4g.medium \
  --engine postgres \
  --master-username geo \
  --master-user-password 'GeoPass123!' \
  --db-name geodb \
  --enable-iam-database-authentication

PGPASSWORD='GeoPass123!' psql \
  "host=localhost port=7000 user=geo dbname=geodb sslmode=verify-full sslrootcert=/tmp/floci-ca.pem" \
  -c "CREATE EXTENSION IF NOT EXISTS postgis; SELECT PostGIS_Version();"
```

## Benchmarks

<p align="center">
  <img src="assets/benchmarks.svg" alt="blood-floci v0.4.0 vs Upstream Floci v2.7.0 Benchmarks" width="960" />
</p>

Head-to-head chart measured on the same Linux x86-64 host (`--ops 400 --concurrency 4 --cold-runs 5`, in-memory storage, persistent HTTP/1.1 keep-alive connections) against the official upstream Quarkus GraalVM native binary (`floci-aws-linux-amd64` v2.7.0). Re-run anytime with the pure-Blood benchmark runner (`mise run bench` / `./build/floci-bench --blood-bin build/blood-floci [--floci-bin PATH]`).

<details>
<summary>Full benchmark tables &amp; core Blood microbenchmarks (<code>blood bench -O3</code>)</summary>

| Metric | `blood-floci` v0.4.0 | Upstream Floci v2.7.0 | Delta |
| --- | ---: | ---: | ---: |
| Binary size | **24.89 MiB** | 393.63 MiB | **15.8× smaller** |
| Cold start (median of 5) | **26.09 ms** | 100.20 ms | **3.8× faster** |
| Idle RSS | **34.74 MiB** | 196.73 MiB | **5.7× less RAM** |
| Peak RSS (VmHWM under load) | **57.06 MiB** | 282.20 MiB | **4.9× less RAM** |
| S3 `GetObject` 1 KiB (4t) | **44,400.4 ops/s** (p50 0.083 ms) | 13,028.7 ops/s (p50 0.261 ms) | **3.4× faster (+240.8%)** |
| S3 `PutObject` 1 KiB (4t) | **32,024.8 ops/s** (p50 0.108 ms) | 5,348.5 ops/s (p50 0.355 ms) | **6.0× faster (+498.8%)** |
| S3 `GetObject` 64 KiB (4t) | **18,718.4 ops/s** (p50 0.179 ms) | 8,080.1 ops/s (p50 0.452 ms) | **2.3× faster (+131.7%)** |
| SQS `Send+Receive` (4t) | **15,236.7 ops/s** (p50 0.246 ms) | 3,693.5 ops/s (p50 1.004 ms) | **4.1× faster (+312.5%)** |
| DynamoDB `GetItem` (4t) | **8,026.3 ops/s** (p50 0.484 ms) | 6,474.6 ops/s (p50 0.382 ms) | **+24.0%** |
| DynamoDB `PutItem` (4t) | 4,656.8 ops/s (p50 0.899 ms) | **6,523.7 ops/s** (p50 0.479 ms) | -28.6% |
| S3 `PutObject` 64 KiB (4t) | 1,013.5 ops/s (p50 3.924 ms) | **5,242.9 ops/s** (p50 0.700 ms) | -80.7% (pure-Blood MD5+SHA256+CRC32) |
| MQTT 3.1.1 Pub/Sub RTT | **40,803.0 msg/s** (p50 **24 µs**, p99 **51 µs**) | — | native broker |

38 microbenchmarks run across 13 packages (`core`, `storage`, `s3`, `sqs`, `dynamodb`, `iam`, `platform`, `cloudwatch`, `gateway`, `rds`, `apigateway`, `universal`, `bench`). Representative medians:

| Core Microbenchmark (`blood bench -O3`) | Median | p95 | Peak RSS |
| --- | ---: | ---: | ---: |
| `floci_storage.bench_scoped_key` | **88.19 ns/iter** | 135.5 ns/iter | 3.3 MiB |
| `floci_gateway.bench_gateway_aws_to_http_response` | **161.3 ns/iter** | 166.4 ns/iter | 3.5 MiB |
| `floci_platform.bench_mqtt_topic_match` | **195.9 ns/iter** | 423.9 ns/iter | 3.3 MiB |
| `floci_gateway.bench_gateway_resolve_iam_target_s3` | **334.9 ns/iter** | 361.2 ns/iter | 3.9 MiB |
| `floci_rds.bench_rds_sql_column_type_from_decl` | **435.6 ns/iter** | 445.4 ns/iter | 3.2 MiB |
| `floci_dynamodb.bench_dynamodb_scan_meta_soa` (vs AoS 582.6 ns) | **561.7 ns/iter** | 575.3 ns/iter | 3.2 MiB |
| `floci_universal.bench_universal_cbor_roundtrip` | **634.7 ns/iter** | 691.5 ns/iter | 3.4 MiB |
| `floci_cloudwatch.bench_cloudwatch_metric_scan_soa` (vs AoS 674.4 ns) | **663.5 ns/iter** | 782.5 ns/iter | 3.4 MiB |

</details>

## Compatibility

Verified against upstream [floci-io/floci](https://github.com/floci-io/floci) `compatibility-tests/` and live PostgreSQL 18.4 + PostGIS 3.6.4:

| Suite | Result | Coverage Notes |
| --- | --- | --- |
| **Java (`sdk-test-java`, v0.2.0 parity wave)** | **263 / 263 (100%)** | All 36 target classes in `bsqlite` mode: S3 Tables & Iceberg Metadata, RDS/Aurora/DocDB/Neptune (Control Plane, JDBC, ForceSSL, IAM Token, Logical Replication, Member Creds, Storage/Subnets/Autoscaling, Zero-ETL, AWS Advanced JDBC Wrapper), CFN RDS Dynamic Refs & DDB Policies, and all 15 DynamoDB suites (PartiQL, PITR, Import/Export, Streams, Kinesis Streaming, Global Tables, Enhanced Client, Concurrency) |
| **Java Live Postgres (`--rds-backend docker`)** | **15 / 15 (100%)** | `RdsJdbcCompatTest`, `RdsForceSslCompatTest`, `RdsIamTokenCompatTest`, and `RdsLogicalReplicationTest` verified against live rootless Podman PostgreSQL 18.4 + PostGIS 3.6.4 with 0 leaked containers |
| **Live PostGIS 3.6.4 & PG 18.4 E2E (`psql`)** | **100% pass** | TLS 1.3 `verify-full`, PostGIS GiST / `ST_DWithin` / `ST_Distance` / `ST_Transform` / `ST_AsMVT`, declarative `PARTITION BY RANGE` + partition pruning, SigV4 IAM auth + PAM rejection, logical replication `IDENTIFY_SYSTEM`, RDS Data API parameterized PostGIS + ACID rollback, `CreateDBSnapshot`/`RestoreDBInstanceFromDBSnapshot`, and `SIGTERM` cleanup |
| **Python (`sdk-test-python`)** | **718 / 718 (100%)** | Full suite including all 14 live MQTT 3.1.1/5.0, Shadow, QoS 1 offline queue & LWT tests + 8/8 IAM enforcement & legacy `DynamoDB_20111205` |
| **Node.js (`sdk-test-node`)** | **507 / 507 (100%)** | Full 37/37 upstream suites on BOTH dual HTTP+`--tls` and full HTTPS+`--tls` (plus **486 / 486** plain HTTP non-TLS), including Kinesis HTTP/2 (`h2` & `h2c`), API Gateway v2 WebSockets (`ws://` & `wss://`), `@connections`, and `execute-api` subdomain routing |
| **Terraform & AWS CDK E2E** | **100% Verified** | `tests/iac/run-terraform.sh` (18 resources across IAM, S3, DynamoDB, SQS, SNS, EventBridge, Lambda, API Gateway v2, RDS, CloudFormation — apply, verify, destroy) + `tests/iac/run-cdk.sh` (`CDKToolkit` bootstrap + ChangeSet deploy/update/destroy) |
| **Container Parity (Podman/Docker)** | **8 / 8 Engines** | `tests/containers/run-containers.sh` + `container_parity_tests.blood`: live Podman `valkey:8-alpine` RESP + `registry:2` OCI v2 push/pull plus MySQL, MariaDB, DocumentDB, Neptune, OpenSearch, and MSK parity with 0 leaked containers |
| **Go (`sdk-test-go`)** | **39 / 39 tests (100%)** | `TestIoT` (13/13), `TestS3*` (8/8), `TestGlue` (CBOR), `TestCognito*`, `TestLambda*`, `TestPipes`, `TestKinesis` including binary event-stream `SubscribeToShard`, and `TestRdsDataApiGoSdk*` (MySQL/PostgreSQL V1/V2) |
| **Blood Workspace** | **457 / 457 (100%)** | 334 pure VM tests (22 `caps: []` packages: unit, `verify` PBT/stateful models/`Spec.refine_out` proofs/mutation gates, 26 `@budget` contracts, 23 VM fuzz roots) + 123 native tests (6 native packages: 106 fast fake-layer/refinement/per-entity-persistence/SDK-compat + 17 `@tag("slow")` live TCP/subprocess/Podman); `--guard`, `--asan`, and `--tsan` clean; 38 `-O3` microbenchmarks across 13 packages; `blood check`, `blood lint` (0 warnings), `bandage audit` (0 new findings) |

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="blood-floci Capability-Isolated Architecture" width="960" />
</p>

28 packages enforced by [bandage.toml](bandage.toml) separate 22 pure service/foundation packages (`caps: []`, runnable on Blood's fast VM test lane) from 6 capability-isolated I/O packages (`pkg/gateway`, `pkg/storage`, `pkg/rds`, `pkg/lambda`, `pkg/docker`, `pkg/bench`). See the in-repo [Bloody documentation site](docs/), [ARCHITECTURE.md](ARCHITECTURE.md) for the full design, and [ROADMAP.md](ROADMAP.md) for upcoming waves.

<details>
<summary>All 28 packages &amp; capabilities</summary>

| Package | Caps | Responsibility |
| --- | --- | --- |
| `pkg/core` | `[]` | 6-protocol classifier (JSON 1.0/1.1, Query XML, REST-XML, REST-JSON, Smithy `rpc-v2-cbor`), JSON↔CBOR bridge, SigV4/SigV2, HTTP/1.1 wire codecs, XML/JSON/Query codecs, SHA-256/MD5/CRC32, canonical 153-service catalog |
| `pkg/crypto_prim` | `[]` | Shared pure-Blood BigUint, RSA, ASN.1 DER, PKCS#1/SPKI/PKCS#8, ECDSA (P-256/P-384/secp256k1), and X.509 primitives (restricted via Bandage to `pkg/kms`, `pkg/edge`, `pkg/cognito`) |
| `pkg/iam` | `[]` | STS (`GetCallerIdentity`, `AssumeRole*`, `GetSessionToken`), IAM CRUD, pre-seeded AWS managed policies, Policy Evaluation & Simulation |
| `pkg/s3` | `[]` | Path & virtual-hosted routing, `aws-chunked`, byte ranges, ETags, versioning/delete markers, multipart uploads + checksums, CORS, Bucket Notifications |
| `pkg/s3tables` | `[]` | S3 Tables control plane (table buckets, namespaces, tables, policies, maintenance, encryption) + full Apache Iceberg REST Catalog (`/iceberg/v1/*`, snapshots, schemas, partition specs, sort orders, commit conflict detection) |
| `pkg/sqs` | `[]` | Dual-protocol (JSON 1.0 + Query XML), binary `MD5OfMessageAttributes`, FIFO dedup/ordering, visibility timeout, delay, DLQ redrive |
| `pkg/sns` | `[]` | Topics/subscriptions (standard & `.fifo`), full `FilterPolicy` engine, `RawMessageDelivery` vs JSON envelope, `PublishBatch` |
| `pkg/dynamodb` | `[]` | Full DynamoDB + legacy `20111205`: GSIs/LSIs, expressions, `Transact*`, PartiQL (`SELECT`/`INSERT`/`UPDATE`/`DELETE`/`BatchExecuteStatement`), PITR & Backups, S3 Import/Export, Streams, Kinesis Streaming Destinations, Global Tables, Resource Policies, Vector Search |
| `pkg/kms` | `[]` | `std.crypto` AES-256-GCM (AAD `EncryptionContext`), HMAC, pure-Blood RSA-2048/3072/4096, ECDSA P-256/P-384/secp256k1, Ed25519, External Key Store / ESD |
| `pkg/ssm` | `[]` | Parameter Store (`String`, `StringList`, `SecureString`), versions/labels, regex `AllowedPattern`, `/aws/reference/secretsmanager/*` |
| `pkg/secretsmanager` | `[]` | Lifecycle, staging labels (`AWSCURRENT`/`AWSPREVIOUS`), soft-delete/restore, `GetRandomPassword`, `BatchGetSecretValue`, resource policies, RDS managed master secrets |
| `pkg/cloudwatch` | `[]` | Metrics (Query XML, JSON 1.0, Smithy CBOR) + Logs (`LogGroups`, `LogStreams`, `FilterLogEvents`, `MetricFilters`, `SubscriptionFilters`), alarms, dashboards |
| `pkg/eventbridge` | `[]` | Buses, rules, pattern matcher (`prefix`/`suffix`/`numeric`/`exists`/`anything-but`/`cidr`), input transformers, Scheduler, EventBridge Pipes |
| `pkg/cognito` | `[]` | User & Identity Pools, pure-Blood RSA-2048 RS256 JWTs, JWKS & OIDC discovery, `/oauth2/token`, federated IDPs, MFA, SES verification codes |
| `pkg/streaming` | `[]` | Kinesis Data Streams (shards, iterators, `PutRecord`/`PutRecords`, `GetRecords`, fan-out consumers), Firehose, Kinesis Analytics v2 |
| `pkg/stepfunctions` | `[]` | STANDARD & EXPRESS state machines, ASL executor (`Pass`, `Task`, `Choice`, `Wait`, `Parallel`, `Map`, `Succeed`, `Fail`, `Retry`/`Catch`, JSONPath & JSONata) |
| `pkg/cloudformation` | `[]` | YAML/JSON template parser, intrinsics (`Ref`, `Fn::GetAtt`, `Fn::Sub`, `Fn::Join`, `Fn::If`, `Fn::FindInMap`, `Fn::ImportValue`), dynamic `{{resolve:secretsmanager:...}}` refs, change sets, stack sets |
| `pkg/apigateway` | `[]` | REST v1 (stages, deployments, models, API keys, `MOCK`/`AWS_PROXY`/`AWS`/`HTTP`, `REQUEST`/`TOKEN` Lambda authorizers) + HTTP/WebSocket v2 |
| `pkg/ec2` | `[]` | VPCs, subnets, route tables, SGs, IGWs/NATs, instances, AMIs, EBS, ENIs, launch templates, Auto Scaling, ELBv2, ECR, ECS, EKS |
| `pkg/edge` | `[]` | ACM (X.509 issue/import/export), Route 53 & Resolver, CloudFront & KeyValueStore, SES v1 (Query XML) + SES v2 (REST-JSON) |
| `pkg/platform` | `[]` | IoT Core + Data Plane (things, certs, policies, shadows, retained msgs, topic rules), S3 Vectors, Glue, Resource Groups, SageMaker, MQTT codec |
| `pkg/universal` | `[]` | Botocore-compiled universal engine covering all **153 canonical AWS services** and **10,241 operations** across all 6 wire protocols |
| `pkg/docker` | `[Net, Clock]` | Pure-Blood Docker & rootless Podman Engine HTTP/1.1 client over `AF_UNIX` & TCP (`inspect`, `exec`, `pull`, `restart`, `logs`, readiness probes, reachability, orphan reconciliation; restricted to `pkg/lambda`, `pkg/rds`, and `pkg/gateway`) |
| `pkg/storage` | `[Fs, Clock]` | In-memory & crash-safe persistent storage backed by pure-Blood `kv.KvDb` LSM WAL |
| `pkg/rds` | `[Clock, Fs, Net, Random, Stdio]` | RDS, Aurora, DocumentDB & Neptune control planes, RDS Data API, PG v3 wire/SCRAM-SHA-256 client, embedded `bsqlite` SQL engine, and live Docker/Podman Postgres/MySQL/MariaDB/Mongo/Gremlin backends |
| `pkg/lambda` | `[Fs, Process, Clock, Random, Net]` | ZIP extraction, native process runner (Python, Node.js, shell/custom) & opt-in Docker/Podman warm RIE pool + pure-Blood Runtime Interface API, async destinations |
| `pkg/gateway` | `[Clock, Env, Fs, Net, Process, Random, Scheduler, Stdio]` | Multi-protocol `BoundMuxServer` (simultaneous HTTP/1.1 + HTTPS TLS 1.3, HTTP/2 `h2`/`h2c`, WebSockets `ws://`/`wss://` via `WsHub`), multi-port PG v3 & raw TCP/TLS relay proxy, live MQTT 3.1.1/5.0 broker, opt-in container manager (ElastiCache, ECR, OpenSearch, MSK, MQ, ECS, Batch, CodeBuild, Athena), IAM enforcement, control plane |
| `pkg/bench` | `[Clock, Env, Fs, Net, Process, Scheduler, Stdio]` | Pure-Blood `floci-bench` runner: HTTP/1.1 keep-alive + SigV4 + MQTT 3.1.1 concurrent workloads, cold-start & `/proc/<pid>/status` RSS/HWM reporting |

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
| `--docker-backends` | `FLOCI_DOCKER_BACKENDS` | `native` | Umbrella container mode: `native` \| `docker` \| `auto` (also per-service `--<svc>-backend`) |
| `--docker-socket` | `FLOCI_DOCKER_SOCKET` / `DOCKER_HOST` | auto-detect | Docker/Podman socket path or `tcp://` URL (auto-detects rootless Podman) |
| `--docker-host-alias` | `FLOCI_DOCKER_HOST_ALIAS` | auto | Override container-to-host alias (`host.containers.internal` / `host.docker.internal`) |
| `--no-docker-reconcile` | `FLOCI_DOCKER_RECONCILE=false` | `true` | Skip orphan container cleanup on startup |
| `--lambda-executor` | `FLOCI_LAMBDA_EXECUTOR` | `process` | `process` \| `docker` \| `auto` \| `mock` |
| `--lambda-warm-pool` | `FLOCI_LAMBDA_WARM_POOL` | `true` | Keep warm Lambda RIE containers alive with LRU eviction |
| `--rds-backend` | `FLOCI_RDS_BACKEND` | `bsqlite` | `bsqlite` (embedded) \| `docker` (`podman`) \| `auto` (Postgres, MySQL, MariaDB, DocDB, Neptune) |
| `--rds-postgres-image` | `FLOCI_RDS_POSTGRES_IMAGE` | `postgres:17` | PostgreSQL image (also `--rds-mysql-image`, `--rds-mariadb-image`, `--docdb-image`, `--neptune-image`) |
| `--<svc>-backend` | `FLOCI_<SVC>_BACKEND` | inherits | Per-service override for `elasticache`, `ecr`, `opensearch`, `msk`, `mq`, `ecs`, `batch`, `codebuild`, `athena` |
| `--tls` | `FLOCI_TLS_ENABLED` | `false` | Enable HTTPS TLS 1.3 with pure-Blood local CA |
| `--iam-enforcement` | `FLOCI_IAM_ENFORCEMENT` | `false` | Enforce IAM policies (alias: `--iam-enforce`) |

**Control plane:** `GET /_floci/health` · `GET /_floci/info` · `GET /_floci/containers` · `GET /_floci/ca.pem` · `POST /_floci/state/reset` · `GET|DELETE /_aws/ses` · `GET /_floci/ses/messages` · `GET /_floci/iam/audit` (`/_localstack/*` aliases supported).

## Development

Requires [Blood `0.0.28`](https://github.com/anomalyco/blood) (auto-installed via [mise.toml](mise.toml)):

```sh
mise run check       # blood check --all-errors
mise run lint        # blood lint (0 warnings/errors)
mise run audit       # bandage audit (0 new findings)
mise run test-fast       # 334 pure VM tests + 106 fast native tests (--skip-tag slow)
mise run test            # 334 pure VM tests + 123 native I/O & integration tests
mise run test-fuzz       # 23 VM fuzz roots across all 22 pure packages (--seeds 16 + --fuzz 2s)
mise run test-sanitizers # --guard, --asan, and --tsan native verification gates
mise run bench-micro     # 38 Blood -O3 microbenchmarks across 13 packages
mise run build       # build/blood-floci
mise run bench       # build & run pure-Blood floci-bench suite
mise run oci         # build OCI image with bpack (no Docker daemon)
mise run docs-check  # validate Bloody documentation site (docs/)
mise run docs-build  # build static Bloody docs into docs/out/
```

## License

[Apache-2.0](LICENSE)