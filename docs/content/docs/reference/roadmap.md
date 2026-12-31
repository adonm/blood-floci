---
title: Roadmap
description: Completed v0.1.0–v0.3.2 milestones and Waves 1–4 toward v1.0.0.
icon: list
---

`0.x` tracks AWS service parity, multi-SDK compatibility, container backends, and deep Blood `0.0.28` architectural alignment. **`1.0.0`** is reserved for sharded concurrency, per-entity crash-safe persistence, 100% cross-SDK parity, and audited TLS/crypto.

## Completed Milestones (`v0.1.0` – `v0.3.2`)

- **v0.1.0 (Pure-Blood Local AWS Emulator):** Single zero-`unsafe`/zero-FFI binary covering 152 AWS services (10,186 operations via botocore-compiled `pkg/universal`), 6 AWS wire protocols, embedded MQTT 3.1.1/5.0 broker, native TLS 1.3 with local P-256 CA, `kv.KvDb` LSM WAL persistence, IAM enforcement, native/Docker Lambda, `mise` + SHA-256 installer + Sigstore provenance + multi-arch GHCR images.
- **v0.2.0 (Dual-Backend RDS/PostGIS, S3 Tables/Iceberg & Full DynamoDB Parity):** Pure-Blood `pkg/docker` (Docker + rootless Podman `AF_UNIX`/TCP), PostgreSQL v3 TLS 1.3 auth-intercepting proxy (`rds.force_ssl`, SigV4 `rds-db`, `rds_iam`, RFC 7677 SCRAM-SHA-256) supporting both embedded `bsqlite` and live PostGIS/PostgreSQL containers; `pkg/s3tables` + Apache Iceberg REST Catalog; DynamoDB PartiQL, PITR, S3 Import/Export, Streams, Global Tables, Resource Policies, Vector Search.
- **v0.3.0 (Multi-Service Opt-In Container Backends & Lock-Free Lambda Callbacks):** Umbrella `--docker-backends native|docker|auto` and per-service overrides across Lambda (warm RIE pool + Runtime Interface API + `http.WorkerPool` lock-free callbacks), RDS/Aurora/DocDB/Neptune, ElastiCache, ECR, OpenSearch, MSK, MQ, ECS, Batch, CodeBuild, and Athena with startup orphan reconciliation and deterministic teardown.
- **v0.3.1 (Formal Verification, Fuzzing & Pure-Blood `floci-bench`):** Wired `pkg/verify` into 13 packages (35+ properties, 6 stateful `Model`/`Sut` explorers, 19 `verify.breaks` mutation gates, 18 `@budget` contracts, 12 VM fuzz roots); Memory-vs-WAL gateway differential testing on `MemFs`; fake capability layers + linear `TempDir` + fast/`@tag("slow")` split; pure-Blood `pkg/bench` (`floci-bench`) + 20 `-O3` microbenchmarks.
- **v0.3.2 (Complete Go SDK Parity & Blood `0.0.28` Upgrade):** Added Kinesis `SubscribeToShard` CRC32 binary event-stream framing (`pkg/streaming`) and RDS Data API Go SDK fixes (`pkg/rds`), reaching **39/39 (100%)** on `sdk-test-go`, upgraded workspace and toolchain to **Blood `0.0.28`** (**368/368** workspace tests: `283` VM + `85` native), and added this Bloody documentation site.

## Wave 1 — Blood `0.0.28` Safety, Security & Resource Ergonomics (`v0.4.0`)

### Track B1 — HashDoS Resistance, Linear Ownership & Contracts (Completed)

- **HashDoS hardening with `std.SecureMap` (Done):** Migrated untrusted HTTP/AWS maps across `pkg/core`, `pkg/s3`, `pkg/dynamodb`, `pkg/sqs`, `pkg/sns`, `pkg/apigateway`, and `pkg/universal` to SipHash-1-3 `std.SecureMap`, seeded from `std.sys.Random` at gateway startup with deterministic `sip_key_from_seed` for `caps: []` VM tests.
- **Complete `linear struct` & `errdefer` coverage (Done):** Converted `ContainerBackendManager` + all 6 `*Slot` structs, `LambdaWarmPool`/`WarmLambdaSlot`/`PreparedLambdaInvoke`/`LambdaState`, and `DockerPgSlot` to linear types with `Vec.new_linear`/`drain_with`; replaced manual rollback ladders in `orchestrator.blood` and `server.blood` with `errdefer`.
- **Eliminate hardcoded `/tmp` paths (Done):** Replaced all host-side `/tmp/floci-*` paths in `orchestrator.blood`, `docker_compute.blood`, and `pkg/lambda/executor.blood` with a linear `RuntimeTempDir` rooted in `--data-dir` or the platform/XDG runtime temp base and cleaned up on `FlociGateway.close()`.
- **Scoped scratch arenas (`provide { std.mem.Arena }`):** Run transient per-request parsing/serialization (HTTP wire normalization, XML/JSON/CBOR/Query codecs, SigV4 canonicalization, PartiQL/ASL evaluation) inside scoped arenas.
- **Design-by-Contract (`requires` / `ensures`):** Add checked contracts on wire framing bounds (PostgreSQL v3 lengths, MQTT remaining-length varints, Kinesis CRC32 envelopes, SigV4 scopes), ARN/ID builders, and storage/queue invariants.
- **Custom `service`/`layer` seams (Done):** Added `floci_docker.DockerEngine` (`Live` + in-memory `Fake` layer) wired into `pkg/docker`, `pkg/lambda`, `pkg/rds`, and `pkg/gateway`, plus pure `caps: []` `floci_core.FlociClock` and `IdGen` services.

## Wave 2 — Concurrency, Granular Persistence & Performance (`v0.5.0`)

### Track B2 — Sharded Concurrency & Structured Tasks

- **Shard the global `FlociGateway` mutex:** Replace the single `Shared<Mutex<FlociGateway>>` with per-service `RwLock`/`Mutex` state holders so concurrent reads/writes across S3, DynamoDB, SQS, SNS, RDS, and KMS run in parallel.
- **Structured concurrency for auxiliary protocol servers:** Migrate `pg_server.blood` and `mqtt_server.blood` from raw `std.sys.Threads` stop loops to `std.tasks.scope` / `CancelToken` / `Channel` under `PoolTasks`.
- **Remove the 12-segment HTTP router workaround:** Replace the 12×7 wildcard route registration in `pkg/gateway/server.blood` with catch-all prefix routing once available in upstream `pkg/http`.

### Track B3 — Fine-Grained Persistence & Blood Performance Idioms *(Complete)*

- **Per-entity KV persistence & external S3 blob store (Done):** All 7 core services (`s3`, `dynamodb`, `sqs`, `sns`, `ssm`, `secretsmanager`, `kms`) persist fine-grained per-entity KV keys (`<service>/<account>/<region>/<id>`) via hash-diffed `StateStore.sync_entities`, with content-addressed SHA-256 external binary blobs + dedup + GC for S3 object payloads and distinct semantics for `memory` / `wal` / `hybrid` / `persistent` (verified via MemFs and `TempDir` suites).
- **Hot/cold splitting, `@derive(std.SoA)` & `blood profile` budgets (Done):** Added `@cold` across multi-protocol error builders, adopted & benchmarked `@derive(std.SoA)` on CloudWatch `MetricPoint.SoA`, DynamoDB `ScanItemMeta.SoA`, and `floci_bench` `LatencySample.SoA`, added `mise run profile` / `profile-compare` CI ratchets, expanded `blood bench` + `@budget` to **38** `-O3` microbenchmarks across **13** packages, and refreshed head-to-head benchmarks against upstream Floci `v2.7.0`.

## Wave 3 — Code Consolidation, Upstream `.Blood` Adoption & Verification (`v0.6.0`)

### Track B4 — Deduplication & Monolith Decomposition

- **Unify ~3.5k LOC of duplicated asymmetric/X.509 crypto (Done):** Extracted shared pure-Blood BigUint / RSA / DER / ECDSA / X.509 primitives into `pkg/crypto_prim` (`caps: []`) consumed by `pkg/kms`, `pkg/edge`, and `pkg/cognito` under Bandage `only_from` isolation.
- **Adopt upstream Blood `.Blood` packages & consolidate HTTP/1.1 wire codecs (Done):** Adopted upstream `metrics` (Prometheus `/_floci/metrics`) and `log` (`EnvFilter` + stderr structured logging) in `pkg/gateway`; consolidated HTTP/1.1 wire framing/chunked parsing into `pkg/core/http1_wire.blood` for `pkg/docker` and `pkg/bench`.
- **Split monolithic files (>2k LOC) & tighten Bandage (Done):** Decomposed every `>2k LOC` file across `lambda`, `rds`, `dynamodb`, `platform`, `ec2`, `apigateway`, `stepfunctions`, and `gateway` (max `1,985 LOC`), cut workspace duplication `3.9%` → **`0.8%`**, moved the inline test out of `pg_server.blood`, and tightened `bandage.toml` (`threshold = 2.0`, `new-access = "error"`, explicit allowlists for all 27 non-gateway packages).
- **Single source of truth for service catalog metadata (Done):** Made `pkg/core/catalog.blood` (`153` services) the SSoT, synchronized `pkg/universal/catalog_data.blood` (`153` services, `10,241` ops), and added `tools/gen_universal_catalog.py --check` plus an enforced 1:1 parity test.

### Track B5 — Verification & Sanitizer Expansion

- **Expand `pkg/verify` to all 28 packages (Done):** Added dedicated `verify_tests.blood` suites to all 15 previously uncovered packages, reaching `28/28` packages (`79` properties/differential checks, `22` stateful `Model`/`Sut` explorers, `78` `verify.breaks` mutation gates, `26` `@budget` contracts, `23` VM fuzz roots across all `22` pure packages; `457/457` tests passing).
- **Add `verify.refine` refinement checks (Done):** Added 5 snapshot-backed `Spec.refine_out` / `try_refine_out` proofs with mutation gates across `pkg/rds` (`bsqlite` SQL translation/transactions), `pkg/s3tables` (Iceberg atomic commits), `pkg/stepfunctions` (ASL execution), `pkg/universal` (multi-protocol CRUD/framing), and `pkg/gateway` (specialized vs universal service routing).
- **Sanitizer & determinism CI gates (Done):** Added `mise run test-guard`, `test-asan`, `test-tsan`, `test-sanitizers`, and `test-fuzz-deep` plus a dedicated `sanitizers` CI job running `--guard`, `--asan`, and `--tsan` on every push/PR and nightly full pure `--guard` + `--seeds 32` + `--fuzz 10s` sweeps.

## Wave 4 — AWS Ecosystem & Compatibility Parity (`v0.7` → `v1.0`) — Complete

- **100% Node.js SDK parity (Done):** Added pure-Blood `BoundMuxServer` (simultaneous HTTP/1.1 + HTTPS TLS 1.3, HTTP/2 `h2` ALPN & `h2c` prior knowledge, RFC 6455 WebSockets `ws://` & `wss://`) + `WsHub` + `execute-api` subdomain cross-region routing, reaching **507/507 (100%)** on both dual HTTP+`--tls` and full HTTPS+`--tls` (plus **486/486** plain HTTP) and wiring Python/Go/Node/Java smoke suites into `.github/workflows/compat.yml` (`mise run test-sdk-smoke`).
- **Expanded container-backed parity tests (Done):** Added deterministic spec/control-plane parity tests (`pkg/gateway/container_parity_tests.blood`) plus `tests/containers/run-containers.sh` (`mise run test-containers`) covering live Podman `valkey:8-alpine` RESP + `registry:2` OCI v2 push/pull alongside MySQL, MariaDB, DocumentDB, Neptune, OpenSearch, and MSK with 0 leaked containers.
- **Terraform & AWS CDK E2E fixture suite (Done):** Added `tests/iac/terraform/` + `run-terraform.sh` (18 resources across 10 AWS services: IAM, S3, DynamoDB, SQS, SNS, EventBridge, Lambda, API Gateway v2, RDS, CloudFormation) and `tests/iac/cdk/` + `run-cdk.sh` (`CDKToolkit` bootstrap + ChangeSet deploy/update/destroy), wired into `mise run test-iac` and `.github/workflows/compat.yml`.

## Upstream Blood Platform Tracking

- **Audited TLS & Crypto:** Blood `pkg/tls` security audit + TLS 1.2/1.3 hardening and upstream RSA/ECDSA/X.509 primitives in `std.crypto`.
- **HTTP Server Routing & HTTP/2:** Catch-all wildcard path routing and HTTP/2 server support for gRPC/event-stream AWS APIs.
- **Compiler & Tooling:** `blood profile` CI regression gates, `BLOOD_DAEMON` incremental compile speedups, and Bandage layer/group rules.
