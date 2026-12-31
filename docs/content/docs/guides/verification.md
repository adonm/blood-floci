---
title: Verification & Quality
description: How blood-floci achieves 100% pass rates across 457 workspace tests, 28/28 pkg/verify formal suites, 5 Spec.refine_out proofs, VM fuzzing, sanitizers, and Bandage gates.
icon: shield
---

`blood-floci` uses a multi-layered verification strategy that takes direct advantage of Blood's capability isolation, VM interpreter, `pkg/verify` framework, native sanitizers, and Bandage static analyzer.

## Test Cohorts (`457 / 457` Passing)

| Cohort | Engine | Count | Scope |
| --- | --- | ---: | --- |
| **Pure AWS Services (`22` `caps: []` packages)** | VM (`BLOOD_TEST_VM=1`) | **334** | Unit tests, `pkg/verify` properties, stateful `Model`/`Sut` explorers, `Spec.refine_out` refinement proofs, `verify.breaks` mutation gates, `@budget` heap contracts, and 23 seeded VM fuzz roots |
| **Fast Native & Fake-Layer (`6` native packages)** | Native (`--skip-tag slow`) | **106** | Fake capability layers (`MemFs`, `Clock.Test`, `Process.Test`, `Random.Fixed`, `Env.Test`, `Stdio.Capture`), Memory-vs-WAL differential gateway suites, `Spec.refine_out` proofs (`pkg/rds`, `pkg/gateway`), SDK protocol compat |
| **Live Integration (`@tag("slow")`)** | Native | **17** | Live loopback TCP HTTP/1.1, TLS 1.3, MQTT 3.1.1/5.0, PostgreSQL v3, Lambda subprocesses, and live Podman/Docker E2E tests |

## Formal Verification with `pkg/verify` (`28 / 28` Packages)

Every workspace package (`28/28`) ships a dedicated `verify_tests.blood` suite covering:

- **79 randomized properties & differential checks** with deterministic shrinking (`verify.property`, `verify.check`, `verify.compare`).
- **22 stateful `Model`/`Sut` explorers** validating real service state machines against simplified reference models across core storage, compute, messaging, identity, networking, and container lifecycle packages.
- **5 snapshot-backed `Spec.refine_out` / `try_refine_out` refinement proofs** checking exact state projection and per-step outputs against live implementations:
  - `pkg/rds` — `bsqlite` SQL translation and ACID transaction semantics (`BEGIN` / `COMMIT` / `ROLLBACK`)
  - `pkg/s3tables` — Apache Iceberg atomic metadata commits and optimistic concurrency
  - `pkg/stepfunctions` — ASL state machine execution (`Task`, `Pass`, `Choice`, `Wait`, `Fail`, `Succeed`)
  - `pkg/universal` — multi-protocol CRUD and framing consistency across JSON, REST, and Query codecs
  - `pkg/gateway` — specialized vs universal service routing exclusivity and `claim_protocol` alignment
- **78 `verify.breaks` mutation gates** proving that deliberate logic bugs are caught by the property, model, and refinement suites.
- **26 `@budget` allocation contracts** asserting bounded heap allocations on hot protocol paths.

## Coverage-Guided VM Fuzzing & Sanitizers

`23` VM fuzz roots (`std.Tape`) exercise untrusted parsers, codecs, and dispatchers across all `22` pure `caps: []` packages:

```sh
mise run test-fuzz        # --seeds 16 and --fuzz 2s across all 22 pure packages (23 fuzz roots)
mise run test-fuzz-deep   # --seeds 32 and --fuzz 10s (nightly CI sweep)
mise run test-sanitizers  # --guard, --asan, and --tsan across fast native + core pure suites
```

## Fake Capability Layers & Linear `TempDir`

Native I/O suites avoid brittle global filesystem or clock state by injecting Blood's fake capability layers:

- `std.sys.MemFs` — in-memory filesystem for `KvDb` WAL differential tests (`Memory` vs `PersistentStore`) and `bsqlite` refinement proofs
- `std.sys.Clock.Test` — deterministic time advancement for TTLs, visibility timeouts, and SigV4 timestamps
- `std.sys.Process.Test`, `std.sys.Random.Fixed`, `std.sys.Env.Test`, `std.sys.Stdio.Capture` — deterministic CLI, banner, and process execution tests
- `std.r#test.TempDir` — linear temporary directory handle cleaned up automatically on scope exit

## Static Analysis & CI Gates

Every push and PR to `main` runs `.github/workflows/ci.yml`:

1. `shellcheck` on `scripts/install.sh` and `scripts/package-release.sh`
2. `blood check --all-errors` across all `28` packages
3. `blood lint` (`allow: []`, `lexicon: true`, strict `0` warnings / `0` errors check)
4. `bandage audit` (0 new findings, 0 baseline suppressions)
5. Pure VM test suite (`334` tests) + seeded & coverage-guided VM fuzzing (`23` fuzz roots across all `22` pure packages)
6. Native I/O & integration test suite (`123` tests)
7. Sanitizer gate job (`sanitizers`): `blood test --guard`, `--asan`, and `--tsan` on every push/PR, plus scheduled/manual nightly full pure `--guard` + `--seeds 32` + `--fuzz 10s` sweeps
8. `blood bench --samples 2 --min-ms 10` microbenchmark smoke check (38 benchmarks across 13 packages) + `blood profile` (`--prove`, `--static`, `--alloc --heap-live --save/--compare`) ratchet
9. Release builds of `blood-floci` and `floci-bench` plus live CLI, `/_floci/health`, `/_floci/info`, and `floci-bench` smoke tests
10. Bloody documentation check (`bloody check --strict && bloody build`)