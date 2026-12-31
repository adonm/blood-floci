# blood-floci Roadmap

`0.x` tracks AWS service parity, multi-SDK compatibility, container backends, and deep Blood `0.0.28` architectural alignment. **`1.0.0`** is reserved for sharded concurrency, per-entity crash-safe persistence, 100% cross-SDK parity, and audited TLS/crypto.

See [ARCHITECTURE.md](ARCHITECTURE.md) and the [Bloody documentation site](docs/) for the current 28-package design, capability map, and known architectural constraints.

---

## Completed Milestones (`v0.1.0` – `v0.3.2`)

- [x] **v0.1.0 (Pure-Blood Local AWS Emulator):** Single zero-`unsafe`/zero-FFI binary covering 152 AWS services (10,186 operations via botocore-compiled `pkg/universal`), 6 AWS wire protocols, embedded MQTT 3.1.1/5.0 broker, native TLS 1.3 with local P-256 CA, `kv.KvDb` LSM WAL persistence, IAM enforcement, native/Docker Lambda, `mise` + SHA-256 installer + Sigstore provenance + multi-arch GHCR images.
- [x] **v0.2.0 (Dual-Backend RDS/PostGIS, S3 Tables/Iceberg & Full DynamoDB Parity):** Pure-Blood `pkg/docker` (Docker + rootless Podman `AF_UNIX`/TCP), PostgreSQL v3 TLS 1.3 auth-intercepting proxy (`rds.force_ssl`, SigV4 `rds-db`, `rds_iam`, RFC 7677 SCRAM-SHA-256) supporting both embedded `bsqlite` and live PostGIS/PostgreSQL containers; `pkg/s3tables` + Apache Iceberg REST Catalog; DynamoDB PartiQL, PITR, S3 Import/Export, Streams, Global Tables, Resource Policies, Vector Search; `263/263` Java parity wave + `15/15` Java live Postgres + `718/718` Python + `117/117` Node v0.2.0 wave.
- [x] **v0.3.0 (Multi-Service Opt-In Container Backends & Lock-Free Lambda Callbacks):** Umbrella `--docker-backends native|docker|auto` and per-service overrides across Lambda (warm RIE pool + Runtime Interface API + `http.WorkerPool` lock-free callbacks), RDS/Aurora/DocDB/Neptune, ElastiCache, ECR, OpenSearch, MSK, MQ, ECS, Batch, CodeBuild, and Athena with startup orphan reconciliation and deterministic teardown.
- [x] **v0.3.1 (Formal Verification, Fuzzing & Pure-Blood `floci-bench`):** Wired `pkg/verify` into 13 packages (35+ properties, 6 stateful `Model`/`Sut` explorers, 19 `verify.breaks` mutation gates, 18 `@budget` contracts, 12 VM fuzz roots); Memory-vs-WAL gateway differential testing on `MemFs`; upgraded native tests to fake capability layers + linear `TempDir` + fast/`@tag("slow")` split; replaced Python benchmarks with `pkg/bench` (`floci-bench`) + 20 `-O3` microbenchmarks.
- [x] **v0.3.2 (Complete Go SDK Parity):** Added Kinesis `SubscribeToShard` CRC32 binary event-stream framing (`pkg/streaming`) and RDS Data API Go SDK fixes (`pkg/rds`), reaching **39/39 (100%)** on `sdk-test-go` and **367/367** workspace tests (`283` VM + `84` native).

---

## Wave 1 — Blood `0.0.28` Safety, Security & Resource Ergonomics (`v0.4.0`)

### Track B1 — HashDoS Resistance, Linear Ownership & Contracts
- [x] **HashDoS hardening with `std.SecureMap`:** Migrated untrusted HTTP/AWS key maps across `pkg/core` (`secure_map.blood`, `AwsRequest.header_map`, `QueryParams.to_secure_map`/`to_secure_multimap`), `pkg/s3`, `pkg/dynamodb`, `pkg/sqs`, `pkg/sns`, `pkg/apigateway`, and `pkg/universal` from unseeded `std.Map` to SipHash-1-3 `std.SecureMap`. Preserved `caps: []` VM determinism via `sip_key_from_seed`/`derive_sip_key` while `FlociGateway.open` seeds per-service `SipKey`s from `std.sys.Random`.
- [x] **Complete `linear struct` & `errdefer` coverage for container/runtime resources:** Converted `ContainerBackendManager` + all 6 `*Slot` structs (`pkg/gateway/docker_containers.blood`), `LambdaWarmPool`/`WarmLambdaSlot`/`PreparedLambdaInvoke`/`LambdaInvokePrep`/`LambdaState` (`pkg/lambda`), `GatewayLambdaPrep` (`pkg/gateway`), and `DockerPgSlot` (`pkg/rds/docker_backend.blood`) to linear types stored in `Vec.new_linear` + drained via `drain_with`. Replaced manual rollback `close()` ladders in `pkg/gateway/orchestrator.blood` and `pkg/gateway/server.blood` with `errdefer`.
- [x] **Eliminate hardcoded `/tmp` paths:** Replaced all host-side `/tmp/floci-*` paths across `pkg/gateway/orchestrator.blood`, `pkg/gateway/docker_compute.blood`, and `pkg/lambda/executor.blood` with a linear `RuntimeTempDir` rooted inside `--data-dir` (when configured) or the platform/XDG runtime temp base (`std.path.temp_base_of_in`) and deterministically removed in `FlociGateway.close()`.
- [x] **Scoped scratch arenas (`provide { std.mem.Arena }`):** Scoped transient per-request scratch slices (`std.slice.new`) inside `provide { std.mem.Arena }` across HTTP header normalization (`pkg/gateway/http_bridge.blood`), ASCII & percent-decoding (`pkg/core/wire.blood`, `query.blood`), SigV4 HMAC key derivation (`pkg/core/sigv4.blood`), CBOR-to-JSON transcoding (`pkg/core/json_util.blood`), PartiQL fingerprinting (`pkg/dynamodb/partiql.blood`), and ASL definition parsing (`pkg/stepfunctions/asl.blood`), passing `blood lint` with zero `dead_provide_arena` findings.
- [x] **Design-by-Contract (`requires` / `ensures`):** Added checked contracts on PostgreSQL v3 frame encoders/readers (`pkg/rds/pg_client.blood`, `pg_wire.blood`), MQTT remaining-length varints (`pkg/platform/mqtt.blood`), Kinesis binary event-stream CRC32 envelopes (`pkg/streaming/kinesis.blood`), SigV4 & digest builders (`pkg/core/sigv4.blood`), ARN/ID/ISO-8601 builders (`pkg/core/ids.blood`, `identity.blood`), and storage/queue/S3/DynamoDB invariants (`pkg/storage`, `pkg/sqs`, `pkg/s3`, `pkg/dynamodb`).
- [x] **Custom `service`/`layer` seams for testability:** Added `floci_docker.DockerEngine` (`Live` + in-memory `Fake` layer) wired into `pkg/docker`, `pkg/lambda`, `pkg/rds`, and `pkg/gateway` with zero-socket fake-layer unit tests, plus pure `caps: []` `floci_core.FlociClock` and `floci_core.IdGen` services (`Fixed` layers + `CallerContext.from_services`) verified on the VM lane.

---

## Wave 2 — Concurrency, Granular Persistence & Performance (`v0.5.0`)

### Track B2 — Sharded Concurrency & Structured Tasks
- [x] **Shard the global `FlociGateway` mutex:** Replaced the single `Shared<Mutex<FlociGateway>>` with a structurally linear, `Shareable` `Shared<FlociGateway>` holding 22 independent per-service `std.sync.Mutex` shards plus leaf `store`/`cfg`/`rng`/`containers`/`runtime_dir`/`ca` shards. Enforced a strict deadlock-free lock hierarchy (snapshot-then-dispatch at lock depth ≤ 1 for 99% of requests and persistence; Tier 0 `containers` → Tier 1 `platform < s3 < cloudwatch < rds` → Tier 2 leaf locks for container/RDS bridge hooks), verified by parallel multi-service S3 + DynamoDB + SQS + KMS concurrency tests.
- [x] **Structured concurrency for auxiliary protocol servers:** Migrated `pkg/gateway/pg_server.blood` (`BoundPgServer`) and `pkg/gateway/mqtt_server.blood` (`BoundMqttBroker`), `server.blood`, `main.blood`, and all gateway integration tests off raw `std.sys.Threads` to structured `std.tasks.scope` / `fork` / `CancelSource` / `CancelToken` tasks under `PoolTasks`, with cooperative `Channel` + `Tasks.Deterministic` + `SimClock` protocol tests.
- [x] **Remove the 12-segment HTTP router workaround:** Replaced the 12×7 fixed-depth wildcard table in `pkg/gateway/server.blood` with native `pkg/http` `0.0.28` terminal catch-all wildcards (`/*rest` + `/{p1}/.../{p4}/*rest` with `ParamEncoding.Encoded` for AWS ARN/key `%2F` paths and `BodyPlan.Worker`), verified end-to-end with 22-segment S3 object PUT/HEAD/GET/DELETE and `%2F` paths over the live HTTP server.

### Track B3 — Fine-Grained Persistence & Blood Performance Idioms *(Complete)*
- [x] **Per-entity KV persistence & external S3 blob store:** Replaced full-service `_snap/<service>` rewrites across all 7 core services (`s3`, `dynamodb`, `sqs`, `sns`, `ssm`, `secretsmanager`, `kms`) with deterministic per-entity KV keys (`<service>/<account>/<region>/<entity-id>` via `floci_core.EntityRecord` / `StateStore.sync_entities` hash-diffing) and content-addressed SHA-256 external binary blobs (`<dir>/blobs/<sha256>.blob`) with deduplication and immediate unreferenced-blob GC for S3 object/part payloads (retaining legacy `_snap/<service>` read fallback). Implemented distinct semantics across all 4 `--storage` modes: `memory` (zero disk writes), `wal` (`kv.Durability.Async`, `auto_compact: false`), `hybrid` (in-memory read/write fast path with dirty-entity/blob buffering flushing atomically via `Durability.Ordered` on threshold/flush/close), and `persistent` (synchronous `Durability.Stable` atomic batches + durable blobs).
- [x] **Hot/cold splitting, `@derive(std.SoA)` & `blood profile` budgets:**
  - Annotated XML/JSON/CBOR/protocol error builders and validation failure helpers with `@cold` across `pkg/core`, `pkg/gateway`, `pkg/s3`, `pkg/sqs`, `pkg/sns`, `pkg/dynamodb`, `pkg/rds`, `pkg/apigateway`, and `pkg/universal`.
  - Adopted and benchmarked `@derive(std.SoA)` on CloudWatch `MetricPoint.SoA` (deduplicated inside `MetricSeries` with contiguous `timestamp_ms` columnar scans), DynamoDB `ScanItemMeta.SoA` TTL/size metadata filtering, and `floci_bench` `LatencySample.SoA` columnar latency sample buffers.
  - Added `mise run profile` & `mise run profile-compare` (`blood profile --prove`, `--static`, and `--alloc --heap-live --save/--compare` CI ratchet) and expanded `blood bench` + `@budget` contracts to `pkg/cloudwatch`, `pkg/gateway`, `pkg/rds`, `pkg/apigateway`, `pkg/universal`, and `pkg/bench` (now **38** `-O3` microbenchmarks across **13** packages).
  - Refreshed head-to-head benchmarks (`assets/benchmarks.svg`, `README.md`, and Bloody docs) against upstream Floci `v2.7.0` on `v0.4.0` binaries (**24.89 MiB** binary, **26.09 ms** cold start, **44.4k ops/s** S3 GET 1 KiB, **32.0k ops/s** S3 PUT 1 KiB, **15.2k ops/s** SQS Send+Receive, **8.0k ops/s** DynamoDB GetItem, **40.8k msg/s** native MQTT).

---

## Wave 3 — Code Consolidation, Upstream `.Blood` Adoption & Verification (`v0.6.0`)

### Track B4 — Deduplication & Monolith Decomposition *(Complete)*
- [x] **Unify ~3.5k LOC of duplicated asymmetric/X.509 crypto:** Extracted shared pure-Blood BigUint, RSA, ASN.1 DER, PKCS#1/SPKI/PKCS#8, ECDSA P-256/P-384/secp256k1, and X.509 certificate primitives into a dedicated pure (`caps: []`) `pkg/crypto_prim` package consumed by `pkg/kms`, `pkg/edge`, and `pkg/cognito` under strict Bandage `only_from` boundaries (removed `pkg/edge/crypto_x509.blood` and duplicated BigUint/DER/RSA/ECDSA code in `pkg/kms` and `pkg/cognito`).
- [x] **Adopt upstream Blood `.Blood` packages & consolidate HTTP/1.1 wire codecs:** Adopted upstream Blood `metrics` (Prometheus `/_floci/metrics` counters/gauges/histograms via `pkg/gateway/metrics.blood`) and `log` (`EnvFilter` + `FmtSink.stderr` structured logging in `pkg/gateway/main.blood`) with `Grant { source: .Blood }` and Bandage `only_from = ["floci_gateway"]`; consolidated shared HTTP/1.1 request/response framing and chunked decoding into `pkg/core/http1_wire.blood` for both `pkg/docker` and `pkg/bench`.
- [x] **Split monolithic files (>2k LOC), cut duplication 3.9% → 0.8%, & tidy test layout:**
  - Decomposed every `>2,000 LOC` module across `pkg/lambda`, `pkg/rds`, `pkg/dynamodb`, `pkg/platform`, `pkg/ec2`, `pkg/apigateway`, `pkg/stepfunctions`, and `pkg/gateway` into cohesive sibling modules (max file across all 316 `.blood` files is now `1,985 LOC`; zero files `>2k LOC`).
  - Eliminated duplicate blocks across all service packages (`bandage dupes`: `3.9%` → **`0.8%`**) and moved the inline `test` block out of `pkg/gateway/pg_server.blood` into `pkg/gateway/gateway_unit_tests.blood`.
  - Tightened `bandage.toml`: explicit per-package `allow` isolation boundaries for all 27 non-gateway packages (including `floci_s3tables`, `floci_rds`, and `floci_crypto_prim`), lowered duplication threshold `4.0` → `2.0`, and promoted `new-access` from `warn` to `error`.
- [x] **Single source of truth for service catalog metadata:** Made `pkg/core/catalog.blood` (`SERVICE_CATALOG_COUNT = 153u64`) the canonical 153-service SSoT, synchronized `pkg/universal/catalog_data.blood` (153 services, 10,241 operations) and `tools/gen_universal_catalog.py --check`, and added an enforced 1:1 parity test in `pkg/universal/universal_tests.blood`.

### Track B5 — Verification & Sanitizer Expansion
- [x] **Expand `pkg/verify` to all 28 packages:** Added dedicated `verify_tests.blood` suites to all 15 previously uncovered packages (`apigateway`, `bench`, `cloudformation`, `cloudwatch`, `cognito`, `crypto_prim`, `docker`, `ec2`, `edge`, `lambda`, `rds`, `s3tables`, `secretsmanager`, `streaming`, `universal`), reaching **28/28 packages** (`79` randomized properties & differential checks, `22` stateful `Model`/`Sut` explorers, `78` `verify.breaks` mutation gates, `26` `@budget` contracts, and `23` seeded/coverage-guided VM fuzz roots across all `22` pure `caps: []` packages; **457/457** workspace tests passing).
- [x] **Add `verify.refine` refinement checks:** Proved full snapshot-backed `Spec.refine_out` / `try_refine_out` refinement with planted-fault mutation gates across 5 critical subsystems: `pkg/rds` (`bsqlite` SQL translation & ACID transactions), `pkg/s3tables` (Iceberg atomic commits & optimistic concurrency), `pkg/stepfunctions` (ASL state machine execution), `pkg/universal` (multi-protocol CRUD & framing), and `pkg/gateway` (specialized vs universal service routing with lazy `UniversalCatalog` loading).
- [x] **Sanitizer & determinism CI gates:** Added `mise run test-guard`, `test-asan`, `test-tsan`, `test-sanitizers`, and `test-fuzz-deep` tasks plus a dedicated `sanitizers` job in `.github/workflows/ci.yml` running `--guard`, `--asan`, and `--tsan` on every push/PR alongside scheduled/manual nightly full pure `--guard` + `--seeds 32` + `--fuzz 10s` sweeps.

---

## Wave 4 — AWS Ecosystem & Compatibility Parity (`v0.7` → `v1.0`)

- [ ] **100% Node.js SDK parity:** Close the remaining gaps on the full upstream `sdk-test-node` HTTP/1.1 & `--tls` suite (`459/490` → `490/490`) and wire automated Python/Go/Java/Node smoke suites into nightly CI.
- [ ] **Expanded container-backed parity tests:** Add automated Podman/Docker compatibility tests for MySQL, MariaDB, DocumentDB, Neptune, ElastiCache (Redis/Valkey), OpenSearch, MSK, and ECR alongside the existing PostgreSQL/PostGIS and Lambda/ECS/Batch/CodeBuild suites.
- [ ] **Terraform & AWS CDK E2E fixture suite:** Maintain a reproducible IaC smoke suite (`terraform apply`/`destroy`, CDK bootstrap + deploy) exercising CloudFormation, IAM, S3, DynamoDB, Lambda, API Gateway, SQS/SNS/EventBridge, and RDS together.

---

## Upstream Blood Platform Tracking

- **Audited TLS & Crypto:** Blood `pkg/tls` security audit + TLS 1.2/1.3 hardening and upstream RSA/ECDSA/X.509 primitives in `std.crypto`.
- **HTTP/2 Server Support:** Native HTTP/2 server support for gRPC and bidirectional event-stream AWS APIs (catch-all wildcard routing landed in `pkg/http` `0.0.28` and Track B2).
- **Compiler & Tooling:** `blood profile` CI regression gates, `BLOOD_DAEMON` incremental compile speedups for 27-package workspaces, and Bandage layer/group rules to replace repetitive per-package `deny` blocks.