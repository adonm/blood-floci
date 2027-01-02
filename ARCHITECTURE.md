# blood-floci Architecture

`blood-floci` is a **100% pure-Blood, capability-isolated local AWS cloud emulator** (`203.9k` LOC across `273` `.blood` files and `27` workspace packages) built on **Blood `0.0.28`** with **zero `unsafe`**, **zero `extern`/FFI**, and **zero Bandage baseline suppressions** (see also the [Bloody documentation site](docs/)):

- **22 pure AWS service & protocol packages (`caps: []`)** runnable on Blood's fast deterministic VM test lane (`334` VM tests + `23` coverage-guided VM fuzz roots)
- **4 capability-isolated I/O adapter packages** (`pkg/docker`, `pkg/storage`, `pkg/lambda`, `pkg/rds`)
- **2 native binary packages** (`pkg/gateway` → `blood-floci`, `pkg/bench` → `floci-bench`)
- **10 direct + 3 transitive official Blood `.Blood` packages** (`http`, `tls`, `kv`, `bsqlite`, `cbor`, `xml`, `yaml`, `regex`, `zip`, `verify`; transitive: `html`, `schedule`, `tls.io`)

---

## 1. Core Blood-Native Design Principles

1. **Zero `unsafe` and zero C/FFI:** Every byte of HTTP/1.1, TLS 1.3, PostgreSQL v3 wire/SCRAM-SHA-256, MQTT 3.1.1/5.0, Docker Engine `AF_UNIX`/TCP client, LSM WAL storage (`kv`), embedded SQL (`bsqlite`), XML/JSON/CBOR/YAML/ZIP codecs, and asymmetric/symmetric crypto is written in safe Blood.
2. **Compile-time capability isolation + Bandage boundary enforcement:**
   - All 21 AWS service packages declare `caps: []` — the compiler statically rejects any host `.Fs`, `.Net`, `.Process`, `.Env`, `.Clock`, `.Random`, or `.Stdio` access inside service logic. Time and randomness are passed explicitly by callers.
   - [`bandage.toml`](bandage.toml) enforces strict hub-and-spoke isolation with `0` baseline findings and `0` `[[suppress]]` blocks: peer AWS service packages cannot import one another; transport/storage/engine deps are pinned via `only_from` (`http`/`tls` → `floci_gateway`, `kv` → `floci_storage`/`floci_gateway`, `zip` → `floci_lambda`, `bsqlite` → `floci_rds`, `floci_docker` → `floci_lambda`/`floci_rds`/`floci_gateway`).
   - [`workspace.blood`](workspace.blood) grants transitive capabilities explicitly with `source: .Blood` (`["http", "schedule"] -> [.Clock]`, `["http", "tls.io"] -> [.Fs, .Net]`), and `pkg/gateway` provides `tls.Unaudited` for `tls.Tls`.
   - [`blood-lint.json`](blood-lint.json) runs with `allow: []` and `lexicon: true` (`0` warnings/errors, `0` inline suppressions).
3. **Zero-dependency default with opt-in real containers:** Out of the box (`--rds-backend bsqlite --lambda-executor process --docker-backends native`), `blood-floci` boots as a single standalone binary with zero external daemons (~15 ms cold start). Opt-in `--docker-backends docker|auto` (or per-service `--<svc>-backend`) delegates to local Docker or rootless Podman via pure-Blood `pkg/docker` over `AF_UNIX`/TCP.
4. **Linear ownership for live I/O resources:** `21` production `linear struct` types and `1` `linear enum` (`PgTlsState`) enforce explicit cleanup via `close(move ...)` and `defer` across `FlociGateway`, `StateStore`/`PersistentStore`, `PgServerHandle`/`PgClientConn`/`PgBackendLink`/`PgWireClient`, `MqttServerHandle`/`MqttConn`, `RdsSqlRuntime`/`SqlDbSlot`/`SqlTxSlot`, `HttpClient`, and `RunningServer`.
5. **Effect injection & formal verification in tests:** Native I/O packages swap host services in tests using `provide { std.sys.MemFs, std.sys.Clock.Test, std.sys.Process.Test, std.sys.Random.Fixed, std.sys.Env.Test, std.sys.Stdio.Capture }` and linear `std.r#test.TempDir`, while all **28/28 packages** ship `verify_tests.blood` suites (`79` properties/differential checks, `22` stateful `Model`/`Sut` explorers, `5` `Spec.refine_out` refinement proofs, `78` `verify.breaks` mutation gates, `26` `@budget` allocation contracts, and `23` VM fuzz roots).

---

## 2. Package Graph & Capability Boundaries

<p align="center">
  <img src="assets/architecture.svg" alt="blood-floci Capability-Isolated Architecture" width="960" />
</p>

### Tier 1 — Pure Foundation & AWS Service Packages (`21` packages, `caps: []`)

Every pure service package depends solely on `floci_core` (plus an optional pure codec dep: `cbor`, `xml`, `yaml`, or `regex`). None can perform host I/O or import sibling service packages.

| Package | LOC | External Deps | `verify` | Responsibility |
| --- | ---: | --- | :---: | --- |
| `floci_core` | 4,072 | `xml`, `cbor` | Yes | 6-protocol classifier, JSON↔CBOR bridge, SigV4/SigV2, XML/JSON/Query codecs, service catalog, config |
| `floci_dynamodb` | 19,631 | — | Yes | DynamoDB + legacy `20111205`, GSIs/LSIs, expressions, `Transact*`, PartiQL, PITR/Backups, Streams, S3 Import/Export, Global Tables, Vector Search |
| `floci_platform` | 17,414 | — | Yes | IoT Core + Data Plane (shadows, certs, rules, MQTT 3.1.1/5.0 codec), S3 Vectors, Glue, Resource Groups, SageMaker, container specs |
| `floci_ec2` | 14,205 | — | — | VPCs, subnets, route tables, SGs, instances, AMIs, EBS, ENIs, Auto Scaling, ELB/ELBv2, ECR, ECS, EKS |
| `floci_apigateway` | 10,553 | — | — | API Gateway REST v1 (stages, deployments, models, authorizers, OpenAPI) + HTTP/WebSocket v2 |
| `floci_edge` | 9,128 | — | — | ACM (pure-Blood X.509v3/DER/P-256), Route 53 & Resolver, CloudFront & KeyValueStore, SES v1/v2 |
| `floci_iam` | 7,510 | — | Yes | STS (`GetCallerIdentity`, `AssumeRole*`, `GetSessionToken`), IAM CRUD, managed policies, policy evaluation & simulation |
| `floci_cognito` | 7,435 | — | — | User & Identity Pools, pure-Blood RS256 JWTs, JWKS/OIDC discovery, `/oauth2/token`, federated IDPs, MFA |
| `floci_stepfunctions` | 7,260 | — | Yes | STANDARD/EXPRESS state machines, ASL executor, JSONPath & JSONata |
| `floci_cloudwatch` | 7,065 | `cbor` | — | CloudWatch Metrics (Query XML, JSON 1.0, Smithy CBOR) + Logs (`FilterLogEvents`, metric/subscription filters), alarms, dashboards |
| `floci_cloudformation` | 6,085 | `yaml` | — | YAML/JSON template parser, intrinsics, `{{resolve:secretsmanager:...}}` dynamic refs, change sets, stack sets |
| `floci_s3tables` | 6,049 | — | — | S3 Tables control plane + Apache Iceberg REST Catalog (`/iceberg/v1/*`) with atomic commit conflict detection |
| `floci_s3` | 5,927 | — | Yes | Path & virtual-hosted routing, `aws-chunked`, ranges, ETags, versioning, multipart + checksums, CORS, notifications |
| `floci_streaming` | 5,910 | — | — | Kinesis Data Streams (`PutRecord*`, `GetRecords`, fan-out `SubscribeToShard` binary event stream), Firehose, Analytics v2 |
| `floci_kms` | 5,058 | — | Yes | AES-256-GCM (AAD `EncryptionContext`), HMAC, RSA-2048/3072/4096, ECDSA P-256/P-384/P-521/secp256k1, Ed25519, XKS |
| `floci_sqs` | 4,042 | — | Yes | Dual-protocol (JSON 1.0 + Query XML), binary `MD5OfMessageAttributes`, FIFO dedup/ordering, visibility, DLQ redrive |
| `floci_universal` | 4,020 | `cbor` | — | Botocore-compiled (`1.43.108`) universal engine covering **152 AWS services** / **10,186 operations** across all 6 wire protocols |
| `floci_sns` | 3,568 | — | Yes | Standard & `.fifo` topics/subscriptions, `FilterPolicy` engine, raw vs JSON delivery, `PublishBatch` |
| `floci_eventbridge` | 2,910 | — | Yes | Buses, rules, pattern matcher (`prefix`/`suffix`/`numeric`/`exists`/`anything-but`/`cidr`), transformers, Scheduler, Pipes |
| `floci_secretsmanager` | 2,182 | — | — | Secret lifecycle, staging labels, soft-delete/restore, `GetRandomPassword`, `BatchGetSecretValue`, RDS managed secrets |
| `floci_ssm` | 2,016 | `regex` | Yes | Parameter Store (`String`, `StringList`, `SecureString`), versions/labels, `AllowedPattern`, Secrets Manager refs |

### Tier 2 — Capability-Isolated I/O Adapters (`4` packages)

| Package | LOC | `caps` | Deps | Responsibility |
| --- | ---: | --- | --- | --- |
| `floci_docker` | 1,766 | `[.Net, .Clock]` | `floci_core` | Pure-Blood Docker & rootless Podman HTTP/1.1 Engine API client over `AF_UNIX`/TCP (`inspect`, `exec`, `pull`, `restart`, `logs`, reachability, orphan reconciliation) |
| `floci_storage` | 916 | `[.Fs, .Clock]` | `floci_core`, `kv` | `StateStore` abstraction over in-memory map and crash-safe `kv.KvDb` LSM WAL (`verify` differential tested) |
| `floci_lambda` | 10,546 | `[.Fs, .Process, .Clock, .Random, .Net]` | `floci_core`, `floci_docker`, `zip` | ZIP extraction, native process runner (Python/Node/shell), warm Docker/Podman RIE pool, pure-Blood Runtime Interface API, async destinations |
| `floci_rds` | 19,767 | `[.Clock, .Fs, .Net, .Random, .Stdio]` | `floci_core`, `floci_docker`, `bsqlite` | RDS/Aurora/DocumentDB/Neptune control planes, RDS Data API, PG v3 wire/SCRAM-SHA-256 client, embedded `bsqlite` + PG/MySQL dialect translator, live Docker/Podman DB backends |

### Tier 3 — Native Binaries (`2` packages)

| Package | LOC | `caps` | Entrypoint | Responsibility |
| --- | ---: | --- | --- | --- |
| `floci_gateway` | 15,977 | `[.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]` | `floci_gateway.main` → `blood-floci` | HTTP/1.1 + TLS 1.3 server (`http.WorkerPool`), hub orchestrator across all 25 packages, cross-service integrations, multi-port PG v3/TCP/TLS relay (`:7000–7099`), MQTT 3.1.1/5.0 broker (`:1883`), container lifecycle manager, IAM enforcement, control plane (`/_floci/*`, `/_localstack/*`) |
| `floci_bench` | 2,884 | `[.Clock, .Env, .Fs, .Net, .Process, .Scheduler, .Stdio]` | `floci_bench.main` → `floci-bench` | Standalone benchmark runner (keep-alive HTTP/1.1 + SigV4 + MQTT 3.1.1 workloads, cold-start timing, `/proc/<pid>/status` RSS/VmHWM) |

---

## 3. Request Lifecycle & 6-Protocol Dispatch Pipeline

```mermaid
flowchart LR
    Client["AWS CLI / SDK / Terraform"] -->|HTTP/1.1 or TLS 1.3 :4566| Server["pkg/gateway/server.blood<br/>(http.WorkerPool + PoolTasks)"]
    Server --> Classify["pkg/core/protocol.blood<br/>6-Protocol Classifier + SigV4"]
    Classify --> IAM{"--iam-enforcement?"}
    IAM -->|Deny| Err403["403 AccessDenied"]
    IAM -->|Allow / Off| Route{"Dispatch in<br/>FlociGateway"}
    Route -->|Specialized| Svc["21 Pure Service Packages<br/>+ pkg/rds + pkg/lambda"]
    Route -->|Fallback| Univ["pkg/universal<br/>(152 services / 10,186 ops)"]
    Route -->|Sync Lambda| Offload["Lock-Free Offload<br/>prepare → WorkerPool exec → finish"]
    Offload -->|Callbacks into :4566| Server
    Svc --> Cross["pkg/gateway/integrations.blood<br/>Cross-Service Side Effects"]
    Cross --> Persist["pkg/storage<br/>(Memory or KvDb WAL)"]
```

1. **Multi-Protocol Transport & Worker Offload (`pkg/gateway/mux_server.blood`, `ws_hub.blood`, `server.blood`):** `BoundMuxServer` runs a non-blocking `std.sys.Poll` reactor paired with a 16-worker `std.tasks.PoolTasks` channel pool. On a single port it auto-detects TLS 1.3 (`0x16` ClientHello peek via `tls.TlsServer` with ALPN `["http/1.1", "h2"]` and pure-Blood local P-256 CA from `pkg/gateway/tls_ca.blood`), HTTP/2 (`h2` ALPN and `h2c` prior knowledge via `http.H2Conn`), arbitrary-depth HTTP/1.1 (including chunked transfer-encoding and `Expect: 100-continue`), and RFC 6455 WebSockets (`ws://` and `wss://`) bridged to API Gateway v2 `@connections` via thread-safe `WsHub`.
2. **Protocol Classification (`pkg/core/protocol.blood`):** Inspects `X-Amz-Target`, `Content-Type`, `Authorization` (SigV4 signing service), `Host` (virtual-hosted S3 buckets), `Action` query/form fields, and URL paths to classify every request into one of 6 AWS wire protocols: `json` (1.0/1.1), `query` (XML), `ec2` (Query XML), `rest-xml`, `rest-json`, or `smithy-rpc-v2-cbor` (transparently bridged via `cbor` ↔ JSON).
3. **IAM Gate (`pkg/gateway/iam_action_map.blood` + `pkg/iam`):** When `--iam-enforcement` is enabled, maps the classified service/operation to an IAM action + resource ARN and evaluates attached policies, explicit denies, and permissions boundaries before dispatch.
4. **Hub-and-Spoke Dispatch & Cross-Service Integrations (`pkg/gateway/orchestrator.blood`, `integrations.blood`):** Because Bandage prevents peer service packages from importing one another, `FlociGateway` holds all service states and mediates every cross-service trigger (S3/SNS/SQS/EventBridge → Lambda, API Gateway → Lambda/DynamoDB/SQS, CloudFormation → service CRUD, StepFunctions `Task` → services, SSM → Secrets Manager, RDS → Secrets Manager).
5. **Per-Service Sharded Locks & Lock-Free Lambda Callbacks:** `FlociGateway` is shared across worker threads via `Shared<FlociGateway>` with **zero global gateway lock** — each of the 22 AWS service states, `StateStore`, `ContainerBackendManager`, `EmulatorConfig`, `Rng64`, and protocol bridges owns its own `std.sync.Mutex` shard. Requests across independent services (S3, DynamoDB, SQS, KMS, etc.) execute concurrently; cross-service integrations and WAL snapshots follow strict snapshot-then-dispatch (lock depth ≤ 1) and a documented Tier 0 → Tier 1 → Tier 2 lock order (`containers` → `platform < s3 < cloudwatch < rds` → leaf locks) guaranteeing zero deadlocks. Synchronous Lambda invocations additionally release the `lambda` shard during `run_prepared_lambda_invoke` so recursive or cross-service Lambda callbacks never block.

---

## 4. Multi-Protocol Listeners & Dual-Backend Containers

<p align="center">
  <img src="assets/rds-pg-architecture.svg" alt="Pure-Blood PostgreSQL v3 TLS 1.3 and Dual-Backend RDS Pipeline" width="960" />
</p>

- **RDS / Aurora / DocumentDB / Neptune Listeners (`pkg/gateway/pg_server.blood`, `pkg/rds`):** Each DB instance/cluster binds a dedicated listener port in `:7000–7099` driven by `BoundPgServer` inside a structured `std.tasks.scope` task under `PoolTasks` with cooperative `CancelSource`/`CancelToken` shutdown and `Shared<Mutex<PgRuntimeBridge>>`:
  - **Embedded mode (`--rds-backend bsqlite`):** Parses PostgreSQL v3 wire frames (`pkg/rds/pg_wire.blood`), enforces `rds.force_ssl`, SigV4 `rds-db` IAM auth tokens, and `rds_iam` rules, and executes translated SQL against `bsqlite` (`pkg/rds/sql_engine.blood`).
  - **Container mode (`--rds-backend docker|auto`):** Spawns real PostgreSQL (including PostGIS), MySQL, MariaDB, MongoDB (DocumentDB), or Gremlin (Neptune) containers via `pkg/docker`. For PostgreSQL, `pg_server.blood` terminates TLS 1.3, validates IAM/`rds_iam` tokens against `pg_auth_members`/`pg_authid`, authenticates upstream via pure-Blood RFC 7677 SCRAM-SHA-256 (`pkg/rds/pg_client.blood`), and splices raw full-duplex traffic. Non-PG engines use `.RawTcp` or `.TlsTcp` bidirectional relay.
- **Embedded IoT MQTT Broker (`pkg/gateway/mqtt_server.blood`, `pkg/platform`):** Runs `BoundMqttBroker` on `:1883` inside the same structured `std.tasks.scope` under `PoolTasks` with cooperative `CancelSource`/`CancelToken` shutdown, backed by pure codec/state in `pkg/platform` (topic matching, QoS 1 offline queues, Device Shadows, retained messages, LWT, IoT Topic Rules) synchronized via `Shared<Mutex<MqttGatewayBridge>>`.
- **Opt-In Container Services (`pkg/docker`, `pkg/gateway/docker_containers.blood`, `docker_compute.blood`):** Auto-detects rootless Podman (`$XDG_RUNTIME_DIR/podman/podman.sock`) and Docker (`/var/run/docker.sock` or `tcp://`), manages warm Lambda RIE pools and container-backed ElastiCache, ECR, OpenSearch, MSK, MQ, ECS, Batch, CodeBuild, and Athena, exposes diagnostics on `GET /_floci/containers`, reconciles orphans on startup (`--no-docker-reconcile`), and tears down managed containers on shutdown and `POST /_floci/state/reset`.

---

## 5. Persistence & State Model

- **`pkg/storage` (`StateStore`):** Wraps either an in-memory `Map<str, str>` (`StorageMode.Memory`) or a crash-safe pure-Blood `kv.KvDb` LSM write-ahead log (`PersistentStore`).
- **Per-Entity KV & External Binary Blob Persistence (Track B3):** All 7 core high-churn services (`s3`, `dynamodb`, `sqs`, `sns`, `ssm`, `secretsmanager`, `kms`) persist fine-grained per-entity KV records under `<service>/<account>/<region>/<entity-id>` via hash-diffed `StateStore.sync_entities` (so mutating 1 entity writes only that entity's KV key rather than rewriting the whole service), while S3 object/part payloads live as content-addressed SHA-256 binary files under `<dir>/blobs/<sha256>.blob` with deduplication and unreferenced-blob GC (remaining lower-churn services still use `_snap/<service>`, and legacy `_snap/*` snapshots remain readable as a fallback on startup).
- **Distinct Storage Modes:** `--storage memory` performs zero filesystem writes; `--storage wal` uses append-only `kv.Durability.Async` (`auto_compact: false`); `--storage hybrid` serves reads/writes from an in-memory fast path with dirty-entity/blob buffering and atomic `Durability.Ordered` flushes on threshold, `flush()`, or `close()`; `--storage persistent` commits synchronous `Durability.Stable` atomic batches and durable blobs on every mutation. `POST /_floci/state/reset` clears all in-memory state, persisted keys/blobs, and managed containers.
- **Verification:** `pkg/storage/verify_tests.blood` and `pkg/gateway/verify_tests.blood` run randomized Memory-vs-WAL differential checks (including midpoint flush, close, and reopen) over `std.sys.MemFs`.

---

## 6. Verification, Fuzzing & Performance Tooling

- **Two-Lane Test Suite (`399` tests: `295` VM + `104` native):**
  - **VM Lane (`mise run test-vm`):** All 22 `caps: []` packages (including `pkg/crypto_prim`) run deterministically on Blood's VM (`--engine vm`), including `35+` `verify.property` suites, `6` stateful `verify.Model`/`Sut` suites (Storage 27 states, S3 59, SQS 43, DynamoDB 17, IAM 16, IoT Core 27), `19` `verify.breaks` fail-first mutation gates, `25` `@budget` allocation contracts, and `12` `std.Tape` coverage-guided VM fuzz roots (`mise run test-fuzz`).
  - **Native Lane (`mise run test-native-fast` / `test-native`):** 6 I/O packages split into `87` fast fake-layer/unit/differential tests (`--skip-tag slow`) and `17` `@tag("slow")` live TCP/subprocess/Podman E2E tests.
- **Benchmarks & Profiling (`blood bench` + `blood profile` + `floci_bench`):** `38` pure `-O3` microbenchmarks across `13` packages (`core`, `storage`, `s3`, `sqs`, `dynamodb`, `iam`, `platform`, `cloudwatch`, `gateway`, `rds`, `apigateway`, `universal`, `bench`) via `mise run bench-micro`, `@cold` error paths + `@derive(std.SoA)` columnar scans, `mise run profile` / `profile-compare` BIR proof + static census + allocation/heap-live ratchets, and the standalone pure-Blood `floci-bench` runner (`pkg/bench`).
- **Cross-SDK Compatibility:** Verified against upstream `floci-io/floci` Java, Python, Node.js, and Go SDK suites plus live PostgreSQL 18.4 + PostGIS 3.6.4 `psql` E2E tests.

---

## 7. Known Architectural Constraints & Engineering Debt

Tracked directly in [ROADMAP.md](ROADMAP.md):

1. **Per-service lock granularity (intra-service contention):** Wave 2 (Track B2) eliminated the global `Shared<Mutex<FlociGateway>>` bottleneck in favor of 22 independent per-service `std.sync.Mutex` shards so cross-service workloads execute in parallel. S3 is now sharded 16 ways by bucket (`pkg/gateway/s3_store.blood`) with a lock-free sharded read cache (256 entries/shard, LRU-bounded) and cross-shard copy/list aggregation, so concurrent same-service reads scale across shards. Remaining services still serialize on a single service mutex until Blood `std.sync` gains `RwLock` or per-table/sub-sharding is added.
2. **Lower-churn service snapshots:** Wave 2 (Track B3) migrated the 7 core high-churn services (`s3`, `dynamodb`, `sqs`, `sns`, `ssm`, `secretsmanager`, `kms`) to hash-diffed per-entity KV keys + external S3 binary blobs and distinct `memory`/`wal`/`hybrid`/`persistent` modes; remaining lower-churn services still persist via `_snap/<service>` JSON documents.
3. **Remaining unseeded `Map`s on lower-traffic services:** Wave 1 migrated untrusted HTTP/AWS hot-path maps (`pkg/core` headers/query, `pkg/s3`, `pkg/dynamodb`, `pkg/sqs`, `pkg/sns`, `pkg/apigateway`, `pkg/universal`) to SipHash-1-3 `std.SecureMap` seeded from `std.sys.Random` at gateway startup; lower-traffic service tables remain candidates for follow-up hardening.
4. **Completed Blood `0.0.28` idiom & verification alignment (Waves 1–3 / Tracks B1–B5):** All five Blood alignment tracks are complete — SipHash `std.SecureMap`, linear container/runtime structs + `errdefer` + `RuntimeTempDir`, scoped `provide { std.mem.Arena }`, `requires`/`ensures` contracts, `DockerEngine`/`FlociClock`/`IdGen` seams, sharded `Shared<FlociGateway>` locks, structured `std.tasks.scope` / `CancelSource` listeners, arbitrary-depth `/*rest` routing, per-entity KV + external S3 blob persistence, `@cold` / `@derive(std.SoA)` + `blood profile` ratchets, unified `pkg/crypto_prim`, upstream `metrics` (`/_floci/metrics`) + `log`, shared `floci_core` HTTP/1.1 wire codecs, `0.8%` workspace duplication with zero `>2k LOC` files, tightened `bandage.toml` (`threshold = 2.0`, `new-access = "error"`, explicit allowlists), canonical 153-service SSoT parity, `28/28` `verify_tests.blood` + `5` `Spec.refine_out` refinement proofs, and `--guard`/`--asan`/`--tsan` + nightly deep-fuzz CI gates. Wave 4 (AWS Ecosystem & Compatibility Parity) is also complete: **507/507 (100%)** upstream `sdk-test-node` parity (HTTP/1.1, HTTP/2, WebSockets, and `--tls`), multi-SDK smoke (`tests/sdk-smoke/`), 8-engine container parity (`tests/containers/`), Terraform (10-service, 18-resource) & AWS CDK E2E fixtures (`tests/iac/`), and nightly `.github/workflows/compat.yml`.