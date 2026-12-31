---
title: Verification & Quality
description: How blood-floci achieves 100% pass rates across 368 workspace tests, pkg/verify formal models, VM fuzzing, @budget contracts, and Bandage gates.
icon: shield
---

`blood-floci` uses a multi-layered verification strategy that takes direct advantage of Blood's capability isolation, VM interpreter, `pkg/verify` framework, and Bandage static analyzer.

## Test Cohorts (`368 / 368` Passing)

| Cohort | Engine | Count | Scope |
| --- | --- | ---: | --- |
| **Pure AWS Services (`21` `caps: []` packages)** | VM (`BLOOD_TEST_VM=1`) | **283** | Unit tests, `pkg/verify` properties, stateful `Model`/`Sut` explorers, `verify.breaks` mutation gates, `@budget` heap contracts, and 12 seeded VM fuzz roots |
| **Fast Native & Fake-Layer (`6` native packages)** | Native (`--skip-tag slow`) | **69** | Fake capability layers (`MemFs`, `Clock.Test`, `Process.Test`, `Random.Fixed`, `Env.Test`, `Stdio.Capture`), Memory-vs-WAL differential gateway suites, SDK protocol compat |
| **Live Integration (`@tag("slow")`)** | Native | **16** | Live loopback TCP HTTP/1.1, TLS 1.3, MQTT 3.1.1/5.0, PostgreSQL v3, Lambda subprocesses, and live Podman/Docker E2E tests |

## Formal Verification with `pkg/verify`

`13` packages (`core`, `storage`, `gateway`, `s3`, `sqs`, `dynamodb`, `iam`, `kms`, `ssm`, `sns`, `eventbridge`, `stepfunctions`, `platform`) ship dedicated `verify_tests.blood` suites covering:

- **35+ randomized properties** with deterministic shrinking (`verify.check`, `verify.Generator`).
- **6 stateful `Model`/`Sut` explorers** validating real service state machines against simplified reference models (S3 buckets/objects, SQS queues/visibility/DLQ, DynamoDB tables/items, IAM policies, SSM parameters, and `StateStore` Memory-vs-WAL equivalence).
- **19 `verify.breaks` mutation gates** proving that deliberate logic bugs are caught by the property/model suites.
- **18 `@budget` allocation contracts** asserting bounded heap allocations on hot protocol paths.

## Coverage-Guided VM Fuzzing

`12` VM fuzz roots exercise untrusted parsers and evaluators across `core`, `s3`, `sqs`, `dynamodb`, `iam`, `kms`, `ssm`, `sns`, `eventbridge`, `stepfunctions`, and `platform`:

```sh
mise run test-fuzz
# Runs --seeds 16 and --fuzz 2s across all 12 VM fuzz roots
```

## Fake Capability Layers & Linear `TempDir`

Native I/O suites avoid brittle global filesystem or clock state by injecting Blood's fake capability layers:

- `std.sys.MemFs` — in-memory filesystem for `KvDb` WAL differential tests (`Memory` vs `PersistentStore`)
- `std.sys.Clock.Test` — deterministic time advancement for TTLs, visibility timeouts, and SigV4 timestamps
- `std.sys.Process.Test`, `std.sys.Random.Fixed`, `std.sys.Env.Test`, `std.sys.Stdio.Capture` — deterministic CLI, banner, and process execution tests
- `std.r#test.TempDir` — linear temporary directory handle cleaned up automatically on scope exit

## Static Analysis & CI Gates

Every push and PR to `main` runs `.github/workflows/ci.yml`:

1. `shellcheck` on `scripts/install.sh` and `scripts/package-release.sh`
2. `blood check --all-errors` across all 27 packages
3. `blood lint` (`allow: []`, `lexicon: true`, strict `0` warnings / `0` errors check)
4. `bandage audit` (0 new findings, 0 baseline suppressions)
5. Pure VM test suite (`289` tests) + seeded & coverage-guided VM fuzzing (`12` fuzz roots)
6. Native I/O & integration test suite (`103` tests)
7. `blood bench --samples 2 --min-ms 10` microbenchmark smoke check (38 benchmarks across 13 packages) + `blood profile` (`--prove`, `--static`, `--alloc --heap-live --save/--compare`) ratchet
8. Release builds of `blood-floci` and `floci-bench` plus live CLI, `/_floci/health`, `/_floci/info`, and `floci-bench` smoke tests
9. Bloody documentation check (`bloody check --strict && bloody build`)
