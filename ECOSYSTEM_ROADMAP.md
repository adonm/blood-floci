# Blood ecosystem reorganization roadmap

Date: 2026-12-31
Status: **Phase 1 & Phase 2 complete** — all extracted community monorepos hardened to Blood `0.0.28` with 0 lint findings, `blood-floci` migrated (~10,500+ net LOC removed), legacy standalone font repos archived, Wave 30–37 DuckBlood ecosystem improvements merged onto `main` across all upstream repos, remaining `adonm` repos aligned to `0.0.28` with 0 lint findings, and `duckblood` pinned to unified `main` releases and verified.

## Locked decisions

- Scope: `blood-floci` + DuckBlood ecosystem repos first (`blood-aws`, `blood-data`, `blood-sql`, `blood-geo`, `blood-inet`, `blood-hnsw`, `blood-bm25`, `blood-xlsx`, `duckblood`), then remaining local `adonm` repos (`mail`, `openpgp`, `qr`, `just`, `zuko`, `cal`, `onnx`, `woff`/`font-raster`, `stt`, `llama`).
- New monorepos: `blood-net`, `blood-crypto`, `blood-font`. Existing ecosystem repos receive domain fits.
- Target Blood toolchain: `0.0.28`.
- Pure `caps: []` reusable cores; I/O/FFI isolated in optional adapter layers or narrow integration forks.
- Adopt std/first-party packages aggressively; narrow integration forks only where caps/APIs do not fit.
- AWS base: fork `guizmaii-opensource/blood-aws` as `adonm/blood-aws-sdk` (upstream issue #42 filed; `aws/emulator` `caps: []`). Standalone `adonm/blood-aws` (`name: "aws"`, `caps: []`) remains independent because Blood enforces single-repo ownership of the `aws.*` namespace prefix and `blood-aws` also covers multi-cloud URIs (`s3://`, `gs://`, `az://`, `r2://`, `hf://`).
- Commit and push directly to `main` per repo; tag releases as phases complete.
- DuckBlood migration is last; keep its pinned revs stable until extracted packages are stable, then update pins once and verify.

## Phase 1 — `blood-floci` extraction & switchover (Complete)

### Extracted & unified community monorepos (all Blood `0.0.28`, 0 lint findings)

| Repo | Tag | Packages | Caps | Verification |
|---|---|---|---|---|
| [`adonm/blood-net`](https://github.com/adonm/blood-net) | `v0.5.2` | `docker`, `mqtt`, `mqtt_broker` | `docker`: `[.Net, .Clock]`; `mqtt`: `[]`; `mqtt_broker`: `[.Net, .Scheduler]` | `check` ok · 0 lint · 32/32 tests |
| [`adonm/blood-crypto`](https://github.com/adonm/blood-crypto) | `v0.4.2` | `asym`, `x509`, `tls_ca` | `asym`, `x509`: `[]`; `tls_ca`: `[.Fs]` | `check` ok · 0 lint · 10/10 tests (incl. verify/model/mutation/fuzz) |
| [`adonm/blood-sql`](https://github.com/adonm/blood-sql) | `v0.4.0` | `sql_dialect`, `pg_wire`, `pg_server`, `sqlparser`, `quack_wire`, `chargewire` | `sql_dialect`, `pg_wire`, `sqlparser`, `quack_wire`: `[]`; `chargewire`: `[.Clock, .Random]`; `pg_server`: `[.Clock, .Fs, .Net]` | `check` ok · 0 lint · 69/69 tests (Wave 34 `sqlparser` perf merged to `main`) |
| [`adonm/blood-data`](https://github.com/adonm/blood-data) | `v0.3.0` | `jsonpath`, `iceberg_rest`, `columnar`, `s3fifo`, `formats`, `iceberg`, `delta`, `ducklake`, `slt`, `tpch` | `jsonpath`, `iceberg_rest`, `columnar`, `slt`, `tpch`: `[]`; lakehouse/VFS: scoped caps | `check` ok · 0 lint · 118/118 tests (Wave 37 columnar/formats/lakehouse merged to `main`) |
| [`adonm/blood-aws-sdk`](https://github.com/adonm/blood-aws-sdk) | `emulator-v0.2.0` | `aws.emulator` (fork of `guizmaii-opensource/blood-aws`) | `aws.emulator`: `[]` | `check` ok · 0 lint · 36/36 tests (RDS IAM SigV4 auth; Iceberg REST deduplicated to `blood-data/iceberg_rest`) |
| [`adonm/blood-font`](https://github.com/adonm/blood-font) | `v0.1.0` | `woff`, `font_raster` | `[]` | `check` ok · 0 lint · 34/34 tests (`blood-woff` & `blood-font-raster` archived) |

### `blood-floci` switchover summary (~10,500+ net LOC removed)

- `pkg/docker/` deleted -> `blood-net/pkg/docker` (`v0.5.2`) with configurable `ca_container_path` (`/etc/floci/ca.pem`) and Floci AWS container env builder; fixed relative `RuntimeTempDir` bug verified by live Podman E2E test.
- `pkg/crypto_prim/` deleted & `pkg/gateway/tls_ca.blood` delegated -> `blood-crypto` (`v0.4.2`: `asym`, `x509`, `tls_ca`).
- `pkg/platform/mqtt.blood` & `pkg/gateway/mqtt_server.blood` broker state machine delegated -> `blood-net/pkg/mqtt` & `mqtt_broker` (`v0.5.2`), keeping only AWS IoT Shadow / presence / HTTP bridge & WAL adapters.
- `pkg/stepfunctions/jsonpath.blood` delegated -> `blood-data/pkg/jsonpath` (`v0.3.0`), keeping only `AslContext`.
- `pkg/s3tables/iceberg_meta.blood` delegated -> `blood-data/pkg/iceberg_rest` (`v0.3.0`).
- `pkg/rds/sql_translate.blood` & `pkg/rds/pg_wire.blood` delegated -> `blood-sql/pkg/sql_dialect` & `pkg/pg_wire` (`v0.4.0`) + `blood-aws-sdk/aws/emulator` (`emulator-v0.2.0`). (`pkg/rds/pg_client.blood` intentionally kept local because official `pkg/pg` requires `tls`/`tls.io`/`.Fs`/`.Clock`/`.Random` outside `floci_rds` boundary and lacks RDS Data API text/array helpers.)
- `pkg/core/{catalog,sigv4,protocol,query,xml_writer}.blood` delegated -> `blood-aws-sdk/aws/emulator` (`emulator-v0.2.0`).
- Dead `http_to_aws_request` in `pkg/gateway/http_bridge.blood` removed; `bandage.toml` updated with strict per-package allowlists (**0 errors**, 0 boundary violations).
- Verification: `blood check --all-errors` ok · `blood test --engine native --skip-tag slow` **428/428 passed** · `blood build --dev pkg/gateway` ok · `bandage` **0 errors**.

## Phase 2 — DuckBlood ecosystem & remaining `adonm` repos (Complete)

### DuckBlood upstream ecosystem unified on `main` (Blood `0.0.28`, 0 lint findings)

Merged unmerged Wave 34/37 performance and lakehouse branches onto `main` alongside `0.0.28` upgrades so `main` is the single source of truth across the ecosystem:

| Repo | Tag | Notes | Verification |
|---|---|---|---|
| `adonm/blood-data` | `v0.3.0` | Merged `wave37/blood-0.0.28` (German `StringViewCol`, Parquet Variant, CSV DFA, DuckLake SQL catalog) + `TempDir.with_prefix` | `check` ok · 0 lint · 118/118 tests |
| `adonm/blood-sql` | `v0.4.0` | Merged `wave34/blood-0.0.26` (`sqlparser` perf) onto `main` with `sql_dialect`/`pg_wire`/`pg_server` | `check` ok · 0 lint · 69/69 tests |
| `adonm/blood-geo` | `v0.4.1` | Bumped `s3fifo` to `blood-data` `v0.3.0`; switched on-disk tests to `TempDir.with_prefix` | `check` ok · 0 lint · 45/45 tests |
| `adonm/blood-aws` | `v0.3.0` | Merged `wave34/blood-0.0.26` (fast S3 XML, buffer-reusing SigV4); kept standalone due to Blood `aws.*` namespace-prefix rule | `check` ok · 0 lint · 25/25 tests |
| `adonm/blood-bm25` | `v0.3.0` | Merged `wave34/blood-0.0.26` (cursors & top-k heap); already uses official `bitmap` | `check` ok · 0 lint · 11/11 tests |
| `adonm/blood-hnsw` | `v0.3.0` | Merged `wave34/blood-0.0.26` (tombstones & filtered search) | `check` ok · 0 lint · 16/16 tests |
| `adonm/blood-xlsx` | `v0.3.0` | Merged `wave34/blood-0.0.26` (zero-alloc tag scans); already uses official `zip` & `xml` | `check` ok · 0 lint · 11/11 tests |
| `adonm/blood-inet` | `main` | Clean `caps: []` zero-dep IPv4/IPv6 CIDR library | `check` ok · 0 lint · 7/7 tests |
| `adonm/duckblood` | `main` | Updated all 13 `package.blood` manifests to unified `main` releases (`v0.3.0`/`v0.4.0`/`v0.4.1`) + `TempDir.with_prefix` | `check` ok · 0 lint · 594/594 tests |

### Official Blood `pkg/` audit notes (`blood-data/pkg/formats`)

- `formats` already delegates to official `snappy`, `lz4`, and `arrow`; `s3fifo` delegates to `tar` and `zip`; `slt` delegates to `regex`; `ducklake` delegates to `bsqlite`.
- Official `blood/pkg/parquet` is in-memory `[u8]` only (no VFS ranged reads, no full row/chunk decoding, no `LZ4_RAW`, no Bloom filters, no nested/GeoParquet metadata), so `formats/parquet_*` stays local.
- Official `blood/pkg/csv` (`caps: []`) can serve as an optional future RFC4180 SIMD fast path, while `formats/csv_reader.blood` remains necessary for DuckDB dialect parity (multi-byte delimiters, sniffing, rejects, custom newlines).
- Official `blood/pkg/bitmap` has no current duplication in `blood-data`; adopt when adding Iceberg v3 Puffin / Delta Deletion Vectors.

### Remaining `adonm` repos audited & aligned to `0.0.28`

| Repo | Status | Verification |
|---|---|---|
| `adonm/blood-woff` | **Archived** -> consolidated into `adonm/blood-font` (`pkg/woff`) | README updated & GitHub repo archived |
| `adonm/blood-font-raster` | **Archived** -> consolidated into `adonm/blood-font` (`pkg/font_raster`) | README updated & GitHub repo archived |
| `adonm/blood-just` | `0.0.28` on `main`, all 143 lint findings resolved, stale `.blood/` removed | `check` ok · 0 lint · 330/330 + 6/6 live binary tests |
| `adonm/zuko` (`blood-zuko`) | `0.0.28` on `main`, all 134 lint findings resolved | `check` ok · 0 lint · 11/11 tests · `bandage` 0 errors |
| `adonm/blood-mail` | `0.0.28` on `main`, stale `.blood/` removed | `check` ok · 0 lint · 9/9 tests |
| `adonm/blood-openpgp` | `0.0.28` on `main`, stale `.blood/` removed | `check` ok · 0 lint · 4/4 tests |
| `adonm/blood-qr` | `0.0.28` on `main` | `check` ok · 0 lint · 9/9 tests |
| `adonm/blood-cal` | `0.0.28` on `main` (distinct from official TZif `pkg/time`) | `check` ok · 0 lint · 14/14 tests |
| `adonm/blood-onnx` | `0.0.28` on `main` (already uses official `proto`, `blas`, `pool`) | `check` ok · 0 lint · 35/35 tests |
| `adonm/blood-stt` | Active `integration` feature branch left untouched (future: `0.0.28` pin, 87 lints, dedupe `ears/gguf.blood` vs official `pkg/gguf`) | `check` ok on `integration` |
| `adonm/llama.blood` | Active `pr26-vulkan` feature branch left untouched (already on `0.0.28` + official `gguf`/`http`; 29 lints on branch) | `check` ok on `pr26-vulkan` |