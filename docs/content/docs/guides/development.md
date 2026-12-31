---
title: Development Guide
description: Build blood-floci from source on Blood 0.0.28, run fast VM and native test loops, and build OCI images.
icon: code
---

`blood-floci` pins **Blood `0.0.28`** in `workspace.blood` and `mise.toml`, and uses [Bandage](https://github.com/anomalyco/bandage) for architecture boundary enforcement and [Bloody](https://bloodydocs.com) for this documentation site.

## Prerequisites

:::steps
### Install Blood `0.0.28`

Use `mise` (reads `mise.toml` automatically) or `blood toolchain install 0.0.28`:

```sh
blood --version
# blood 0.0.28 (...)
```

### Fetch locked packages

`package.lock` pins all 13 official `.Blood` packages for `0.0.28`:

```sh
blood pkg fetch
```

### Run the verification gate

```sh
mise run check       # blood check --all-errors
mise run lint        # blood lint (0 warnings/errors)
mise run audit       # bandage audit (0 new findings)
mise run test-fast   # 336 pure VM tests + 110 fast native tests (--skip-tag slow)
```
:::

## `mise` Task Reference

| Task | Command / Purpose |
| --- | --- |
| `mise run check` | `blood check --all-errors` across all 28 workspace packages |
| `mise run lint` | `blood lint` with `allow: []` and `lexicon: true` (0 errors, 0 warnings) |
| `mise run audit` | `bandage audit` boundary & static quality checks (0 new findings) |
| `mise run test-vm` | All `22` pure `caps: []` packages on the Blood VM lane (`334` tests) |
| `mise run test-native-fast` | Fast native I/O & fake-layer tests (`106` tests, `--skip-tag slow`) |
| `mise run test-native` | All `6` native packages including `@tag("slow")` live TCP/Podman suites (`123` tests) |
| `mise run test-fast` | Inner-loop fast suite (`test-vm` + `test-native-fast`, `446` tests) |
| `mise run test` | Complete workspace suite (`test-vm` + `test-native`, `464` tests) |
| `mise run test-sdk-smoke` | Live multi-SDK smoke suite (Node HTTP/1.1+H2+TLS, Python `boto3`, Go `aws-sdk-go-v2`, AWS CLI) |
| `mise run test-containers` | Live Podman/Docker container parity suite (ElastiCache Valkey, ECR `registry:2`, MySQL/MariaDB, DocDB, Neptune, OpenSearch, MSK) |
| `mise run test-iac` | Live Terraform (10-service apply/verify/destroy) and AWS CDK (bootstrap + ChangeSet deploy/update/destroy) E2E fixtures |
| `mise run test-fuzz` | `23` VM fuzz roots across all `22` pure packages (`--seeds 16` + `--fuzz 2s`) |
| `mise run test-fuzz-deep` | Extended VM fuzzing (`--seeds 32` + `--fuzz 10s`) across all `22` pure packages |
| `mise run test-guard` | Runtime guard checks (`--guard`) across fast native suites + core pure packages |
| `mise run test-asan` | AddressSanitizer (`--asan`) across fast native suites |
| `mise run test-tsan` | ThreadSanitizer (`--tsan`) across fast native suites |
| `mise run test-sanitizers` | Combined `--guard`, `--asan`, and `--tsan` verification gate |
| `mise run bench-micro` | `38` Blood `-O3` microbenchmarks across `13` packages (including `@derive(std.SoA)` scans) |
| `mise run profile` | Run `blood profile --prove`, `--static`, and `--alloc --heap-live --save` baseline capture |
| `mise run profile-compare` | Compare current binary size & allocations against saved profile baseline (exits 2 on regression) |
| `mise run build` | Build release `build/blood-floci` binary |
| `mise run build-dev` | Build fast development `build-dev/blood-floci` binary |
| `mise run build-bench` | Build standalone pure-Blood `build/floci-bench` runner |
| `mise run bench` | Run `floci-bench` head-to-head benchmark suite |
| `mise run oci` / `oci-minimal` | Build runtime or minimal (~52 MiB) OCI image with `bpack` (no Docker daemon) |
| `mise run docs-check` | Run `bloody check --strict` inside `docs/` |
| `mise run docs-build` | Build static Bloody site into `docs/out/` |

## Inner-Loop Tips

- **Fast pure-package iteration:** Target a single pure package on the VM lane to skip native linking:

```sh
BLOOD_TEST_VM=1 blood test pkg/s3
```

- **Focused native test:** Run one test by name on the native engine:

```sh
blood test 'floci_gateway.sdk compat 7' --engine native
```

- **Separate dev vs release outputs:** Always keep development builds under `build-dev/` and release builds under `build/`.
- **Adding a new service dependency:** Never import one AWS service package from another — `bandage audit` will reject peer-service edges. Route cross-service orchestration through `pkg/gateway/orchestrator.blood` and `pkg/gateway/integrations.blood`.
