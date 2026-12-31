---
title: Architecture Overview
description: Core Blood-native design principles, hub-and-spoke dispatch, persistence model, and known architectural constraints.
icon: layers
---

`blood-floci` is a **100% pure-Blood, capability-isolated local AWS cloud emulator** (`215.6k` LOC across `330` `.blood` files and `28` workspace packages) built on **Blood `0.0.28`** with **zero `unsafe`**, **zero `extern`/FFI**, and **zero Bandage baseline suppressions**.

![blood-floci Capability-Isolated Architecture](/blood-floci/assets/architecture.svg)

## Workspace Composition

- **22 pure AWS service & protocol packages (`caps: []`)** runnable on Blood's fast deterministic VM test lane (`334` VM tests + `23` coverage-guided VM fuzz roots).
- **4 capability-isolated I/O adapter packages** (`pkg/docker`, `pkg/storage`, `pkg/lambda`, `pkg/rds`).
- **2 native binary packages** (`pkg/gateway` → `blood-floci`, `pkg/bench` → `floci-bench`).
- **12 direct + 3 transitive official Blood `.Blood` packages** (`http`, `tls`, `kv`, `bsqlite`, `cbor`, `xml`, `yaml`, `regex`, `zip`, `verify`, `metrics`, `log`; transitive: `html`, `schedule`, `tls.io`).

## Core Blood-Native Design Principles

1. **Zero `unsafe` and zero C/FFI:** Every byte of HTTP/1.1, TLS 1.3, PostgreSQL v3 wire/SCRAM-SHA-256, MQTT 3.1.1/5.0, Docker Engine `AF_UNIX`/TCP client, LSM WAL storage (`kv`), embedded SQL (`bsqlite`), XML/JSON/CBOR/YAML/ZIP codecs, and asymmetric/symmetric crypto is written in safe Blood.
2. **Compile-time capability isolation + Bandage boundary enforcement:**
   - All 21 AWS service packages declare `caps: []` — the compiler statically rejects any host `.Fs`, `.Net`, `.Process`, `.Env`, `.Clock`, `.Random`, or `.Stdio` access inside service logic. Time and randomness are passed explicitly by callers.
   - `bandage.toml` enforces strict hub-and-spoke isolation with `0` baseline findings and `0` `[[suppress]]` blocks: peer AWS service packages cannot import one another, and transport/storage/engine deps are pinned via `only_from`.
   - `workspace.blood` grants transitive capabilities explicitly with `source: .Blood` (`["http", "schedule"] -> [.Clock]`, `["http", "tls.io"] -> [.Fs, .Net]`), and `pkg/gateway` wires `tls.Unaudited` for `tls.Tls`.
   - `blood-lint.json` runs with `allow: []` and `lexicon: true` (`0` warnings/errors, `0` inline suppressions).
3. **Zero-dependency default with opt-in real containers:** Out of the box (`--rds-backend bsqlite --lambda-executor process --docker-backends native`), `blood-floci` boots as a single standalone binary with zero external daemons (~15 ms cold start). Opt-in `--docker-backends docker|auto` delegates to local Docker or rootless Podman via pure-Blood `pkg/docker`.
4. **Linear ownership for live I/O resources:** Linear structs and enums enforce explicit cleanup via `close(move ...)` and `defer`/`errdefer` across structurally linear `FlociGateway`, `RuntimeTempDir`, `StateStore`/`PersistentStore`, `ContainerBackendManager` + 6 `*Slot`s, `LambdaState`/`LambdaWarmPool`/`WarmLambdaSlot`, `BoundPgServer`/`PgClientConn`/`PgBackendLink`/`PgWireClient`/`PgTlsState`, `BoundMqttBroker`/`MqttConn`, `RdsSqlRuntime`/`DockerPgSlot`/`SqlDbSlot`/`SqlTxSlot`, `HttpClient`, and `RunningServer`.
5. **Effect injection & formal verification in tests:** Native I/O packages swap host services in tests using `provide { std.sys.MemFs, std.sys.Clock.Test, std.sys.Process.Test, std.sys.Random.Fixed, std.sys.Env.Test, std.sys.Stdio.Capture }` and linear `std.r#test.TempDir`, while all **28/28 packages** run `pkg/verify` property tests, stateful `Model`/`Sut` explorers, `5` `Spec.refine_out` refinement proofs, `verify.breaks` mutation gates, `@budget` allocation contracts, and `23` VM fuzz roots.

## Persistence & State Model

- **`pkg/storage` (`StateStore`):** Wraps either an in-memory `Map<str, str>` (`StorageMode.Memory`) or a crash-safe pure-Blood `kv.KvDb` LSM write-ahead log (`PersistentStore`).
- **Per-Entity KV & External Binary Blobs (Track B3):** All 7 core high-churn services (`s3`, `dynamodb`, `sqs`, `sns`, `ssm`, `secretsmanager`, `kms`) persist per-entity KV records (`<service>/<account>/<region>/<id>`) via hash-diffed `StateStore.sync_entities`, with content-addressed SHA-256 external binary blobs + dedup + GC for S3 object/part payloads and legacy `_snap/*` read fallback.
- **Distinct Storage Modes & Reset:** `memory` (zero disk writes), `wal` (`Durability.Async`, `auto_compact: false`), `hybrid` (in-memory read/write fast path + dirty buffering flushing atomically on threshold/flush/close), and `persistent` (synchronous `Durability.Stable` commits + durable blobs). `POST /_floci/state/reset` clears all in-memory state, persisted keys/blobs, and managed containers.

## Known Architectural Constraints

Tracked directly on the [Roadmap](../reference/roadmap.md):

1. **Per-service lock granularity (intra-service contention):** Wave 2 (Track B2) eliminated the global `Shared<Mutex<FlociGateway>>` lock in favor of 22 independent per-service `std.sync.Mutex` shards inside `Shared<FlociGateway>` so independent services execute in parallel. Concurrent reads targeting the *same* service still serialize on that service's mutex until `RwLock` or sub-service sharding lands.
2. **Lower-traffic service persistence & unseeded maps:** Track B3 migrated the 7 high-churn core services to per-entity KV records + external S3 binary blobs, while lower-traffic services continue using `_snap/<service>` snapshots and unseeded `Map`s on internal non-hot paths.
3. **Completed Blood `0.0.28` alignment (Waves 1–3 / Tracks B1–B5):** All five Blood alignment tracks are complete — `std.SecureMap`, linear runtime ownership + `errdefer`, scoped arenas, `requires`/`ensures` contracts, `DockerEngine`/`FlociClock`/`IdGen` seams, sharded `Shared<FlociGateway>`, structured concurrency, `/*rest` routing, per-entity KV + S3 blobs, `@cold`/`@derive(std.SoA)` + `blood profile` ratchets, unified `pkg/crypto_prim`, upstream `metrics`/`log`, `0.8%` duplication with zero `>2k LOC` files, canonical 153-service SSoT, `28/28` `verify_tests.blood` + `5` `Spec.refine_out` proofs, and `--guard`/`--asan`/`--tsan` + nightly deep-fuzz CI gates.

## Deep Dives

:::cards
::card[Package Graph & Capabilities](./packages.md){icon=folder}
Tier 1–3 breakdown of all 28 workspace packages and Bandage boundary rules.
::card[Protocols & Listeners](./protocols.md){icon=globe}
6-protocol dispatch pipeline, lock-free Lambda offload, PG v3 TLS 1.3, and MQTT 3.1.1/5.0.
::card[Dual-Backend Containers](./containers.md){icon=cpu}
Pure-Blood Docker/Podman Engine API client, SCRAM-SHA-256 relay, and lifecycle management.
::card[Blood 0.0.28 Alignment](./blood-alignment.md){icon=code}
Current adoption matrix of Blood 0.0.28 features and Wave 1–3 alignment targets.
:::
