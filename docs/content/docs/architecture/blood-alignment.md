---
title: Blood 0.0.28 Alignment
description: How blood-floci uses Blood 0.0.28 capabilities, linear ownership, effect layers, and verification today — plus Wave 1–3 targets.
icon: code
---

`blood-floci` is built specifically to showcase Blood's compile-time capability safety, linear resource ownership, effect injection, and built-in formal verification on a real 200k+ LOC distributed systems codebase.

## Blood `0.0.28` Adoption Matrix

| Blood `0.0.28` Feature / Idiom | Current Adoption in `blood-floci` | Upcoming Wave Target |
| --- | --- | --- |
| Zero `unsafe` & zero FFI | **100%** (`0` `unsafe`, `0` `extern` across all 28 packages & 330 `.blood` files) | Maintain strict zero-unsafe / zero-FFI invariant |
| Manifest `caps` & `Grant { source: .Blood }` | `22/28` packages strictly `caps: []`; `4` I/O adapters + `2` binaries; explicit `Grant { source: .Blood }` in `workspace.blood` + Bandage `new-access = "error"` | Keep all service & primitive packages pure |
| `service` / `layer` / `provide` | `std.sys.*` host & fake layers, `std.tasks.PoolTasks`, `http.Exchange`/`WorkerHandler`/`WorkerLane`, explicit `tls.Tls`, **`floci_docker.DockerEngine` (`Live`/`Fake`)**, and pure `caps: []` **`floci_core.FlociClock` / `IdGen`** | Expand `DockerEngine` injection across remaining container call paths |
| `linear` types + `defer` / `errdefer` | **`35` production `linear struct`s + `2` `linear enum`s** (including `ContainerBackendManager` + 6 `*Slot`s, `LambdaWarmPool`/`WarmLambdaSlot`/`LambdaState`, `DockerPgSlot`, `RuntimeTempDir`), `Vec.new_linear`/`drain_with`, and `errdefer` rollback in `orchestrator.blood` & `server.blood` | Maintain 100% linear coverage for all new runtime handles |
| `blood lint` (`lexicon: true`) & Bandage | `blood-lint.json` (`allow: []`, `lexicon: true`): `0` errors, `0` warnings; `bandage.toml`: `threshold = 2.0` (actual `0.8%`), `new-access = "error"`, explicit allowlists across all 27 non-gateway packages, `0` audit errors | Adopt Bandage `layers` shorthand when upstream adds it |
| `pkg/verify` + VM fuzzing + `@budget` + Sanitizers | **`28/28` packages** with `verify_tests.blood` (`79` properties/differential checks, `22` stateful `Model`/`Sut` explorers, `5` `Spec.refine_out` proofs across RDS/S3Tables/StepFunctions/Universal/Gateway, `78` `verify.breaks` mutation gates, `26` `@budget` contracts, `23` VM fuzz roots across all `22` pure packages) + PR/nightly `--guard`, `--asan`, `--tsan` CI gates | Maintain 100% package verification coverage & sanitizer gates across Wave 4 features |
| `std.SecureMap` (HashDoS defense) | **Adopted across untrusted HTTP/AWS hot paths** (`pkg/core` headers/query, `pkg/s3`, `pkg/dynamodb`, `pkg/sqs`, `pkg/sns`, `pkg/apigateway`, `pkg/universal`) with `std.sys.Random` startup seeding + deterministic `sip_key_from_seed` for `caps: []` VM suites | Extend to remaining lower-traffic services as needed |
| Scoped `provide { std.mem.Arena }` | **`7` active scratch arena regions** (`std.slice.new` + codecs) across HTTP headers, ASCII/percent codecs, SigV4 HMAC derivation, CBOR-to-JSON, PartiQL fingerprinting, and ASL definition parsing (`0` `dead_provide_arena` lints) | Expand arena reuse into XML/JSON hot loops in Wave 2 |
| `requires` / `ensures` contracts | **`42` checked `requires`/`ensures` contract clauses** across PG v3 framing, MQTT varints, Kinesis CRC32 event streams, SigV4/digests, ARN/ID/ISO-8601 builders, and storage/queue/S3/DynamoDB invariants | Expand to Iceberg/PartiQL/IAM invariants in Wave 3 |
| Structured concurrency (`std.tasks.scope`) | **100% across `pkg/gateway`**: `http.WorkerPool`, `BoundPgServer` (`pg_server.blood`), and `BoundMqttBroker` (`mqtt_server.blood`) all run as `scope`/`fork` tasks under `PoolTasks` with cooperative `CancelSource`/`CancelToken` shutdown, plus deterministic `Channel` + `Tasks.Deterministic` + `SimClock` protocol tests (zero `std.sys.Threads` in `pkg/gateway`) | Maintain structured concurrency across all background listeners |
| Sharded `Shared<T>` concurrency & arbitrary-depth `pkg/http` routing | **22 independent per-service `std.sync.Mutex` shards** inside `Shared<FlociGateway>` (zero global lock; strict snapshot-then-dispatch + Tier 0→1→2 lock hierarchy) and native `pkg/http` `/*rest` + encoded-prefix `BodyPlan.Worker` routing (zero path depth cap) | Add `RwLock` / sub-service sharding if intra-service read hotspots appear |
| `@cold`, `@derive(std.SoA)`, `blood profile` | **`@cold` across multi-protocol error builders**, **`@derive(std.SoA)`** on CloudWatch `MetricPoint.SoA`, DynamoDB `ScanItemMeta.SoA`, and `floci_bench` `LatencySample.SoA`, **`38` `blood bench -O3` microbenchmarks across `13` packages**, and **`mise run profile` / `profile-compare`** BIR proof + static census + allocation/heap-live CI ratchets | Expand `@budget` & `profile --compare` coverage to new Wave 3 modules |

## Highlights from the Blood `0.0.28` Migration

Upgrading from Blood `0.0.26` to `0.0.28` exercised several key compiler and standard-library improvements:

- **Explicit `Grant { source: .Blood }` provenance:** Transitive capability grants in `workspace.blood` now explicitly declare `source: .Blood`.
- **Explicit `tls.Tls` service wiring:** `http.BoundServer.run_tls` and `run_tls_on_signals` now take an opaque `tls.Server` minted via `tls.Tls.open_server` and require `tls.Tls` in `needs`, with `tls.Unaudited` provided explicitly at the binary and test roots.
- **`bsqlite` `.Random` capability accounting:** `bsqlite` `0.0.28` surfaces its `.Random` requirement for SQL `random()`/`randomblob()` in `pkg/rds/package.blood` and `pkg/gateway/package.blood`.
- **Stricter ownership settling & `lexicon: true` linting:** String-interpolation locals now settle as owned `str` (resolved cleanly in `pkg/rds/data_api.blood`), `banned_knob_name` covers private `Err`-suffixed types (`CliParseError`, `BatchSecretError`), and `unwired_export` caught two test-only helpers that were removed.
