# Blood ecosystem reorganization roadmap

Date: 2026-12-31
Status: **Phase 1 complete** (all 5 community repos extracted, audited, hardened to 0 lint findings, tagged, pushed; `blood-floci` migrated & verified).

## Locked decisions

- Scope: `blood-floci` + DuckBlood ecosystem repos first (`blood-aws`, `blood-data`, `blood-sql`, `blood-geo`, `blood-inet`, `blood-hnsw`, `blood-bm25`, `blood-xlsx`, `duckblood`), then remaining local `adonm` repos (`mail`, `stt`, `llama`, `openpgp`, `qr`, `xlsx`, `woff`, `just`, `onnx`, `zuko`).
- New monorepos: `blood-net`, `blood-crypto`, `blood-font`. Existing ecosystem repos receive domain fits.
- Target Blood toolchain: `0.0.28`.
- Pure `caps: []` reusable cores; I/O/FFI isolated in optional adapter layers or narrow integration forks.
- Adopt std/first-party packages aggressively; narrow integration forks only where caps/APIs do not fit.
- AWS base: fork `guizmaii-opensource/blood-aws` as `adonm/blood-aws-sdk`; upstream issue filed (#42); pure server/emulator additions live in `aws/emulator` (`caps: []`).
- Commit and push directly to `main` per repo; tag releases as phases complete.
- DuckBlood migration is last; keep its pinned revs stable until extracted packages are stable, then update pins once and verify.

## Phase 1 — `blood-floci` extraction & switchover (Complete)

### Extracted & hardened community repos (all Blood 0.0.28, 0 lint findings)

| Repo | Tag | Packages | Caps | Verification |
|---|---|---|---|---|
| [`adonm/blood-net`](https://github.com/adonm/blood-net) | `v0.5.0` | `docker`, `mqtt`, `mqtt_broker` | `docker`: `[.Net, .Clock]`; `mqtt`, `mqtt_broker`: `[]` | `check` ok · 0 lint · 18/18 tests |
| [`adonm/blood-crypto`](https://github.com/adonm/blood-crypto) | `v0.4.2` | `asym`, `x509`, `tls_ca` | `asym`, `x509`: `[]`; `tls_ca`: `[.Fs]` | `check` ok · 0 lint · 10/10 tests (incl. verify/model/mutation/fuzz) |
| [`adonm/blood-sql`](https://github.com/adonm/blood-sql) | `v0.3.0` | `sql_dialect`, `pg_wire`, `pg_server` (+ existing `sqlparser`, `quack_wire`, `chargewire`) | `sql_dialect`, `pg_wire`: `[]`; `pg_server`: `[.Clock, .Fs, .Net]` | `check` ok · 0 lint · 9/9 tests (AWS IAM decoupled; TLS CA deduplicated via `tls_ca`) |
| [`adonm/blood-data`](https://github.com/adonm/blood-data) | `v0.2.0` | `jsonpath`, `iceberg_rest` (+ existing 8 data packages) | `jsonpath`, `iceberg_rest`: `[]` | `check` ok · 0 lint · 22/22 tests |
| [`adonm/blood-aws-sdk`](https://github.com/adonm/blood-aws-sdk) | `emulator-v0.2.0` | `aws.emulator` (fork of `guizmaii-opensource/blood-aws`) | `aws.emulator`: `[]` | `check` ok · 0 lint · 36/36 tests (incl. RDS IAM SigV4 auth; Iceberg REST deduplicated to `blood-data/iceberg_rest`) |
| [`adonm/blood-font`](https://github.com/adonm/blood-font) | `v0.1.0` | `woff`, `font_raster` | `[]` | `check` ok · 0 lint · 34/34 tests |

### `blood-floci` switchover summary (~9,500+ net LOC removed)

- `pkg/docker/` deleted -> consumes `blood-net/pkg/docker` (`v0.5.0`) with configurable `ca_container_path` (`/etc/floci/ca.pem`) and Floci AWS container env builder; fixed relative `RuntimeTempDir` bug caught by live Podman E2E test.
- `pkg/crypto_prim/` deleted & `pkg/gateway/tls_ca.blood` delegated -> consumes `blood-crypto` (`v0.4.2`: `asym`, `x509`, `tls_ca`).
- `pkg/platform/mqtt.blood` codec/matcher delegated -> consumes `blood-net/pkg/mqtt` (`v0.5.0`), keeping only AWS IoT Shadow topic helpers.
- `pkg/stepfunctions/jsonpath.blood` delegated -> consumes `blood-data/pkg/jsonpath` (`v0.2.0`), keeping only `AslContext`.
- `pkg/s3tables/iceberg_meta.blood` delegated -> consumes `blood-data/pkg/iceberg_rest` (`v0.2.0`).
- `pkg/rds/sql_translate.blood` & `pkg/rds/pg_wire.blood` (RDS IAM) delegated -> consumes `blood-sql/pkg/sql_dialect` (`v0.3.0`) and `blood-aws-sdk/aws/emulator` (`emulator-v0.2.0`).
- `pkg/core/catalog.blood`, `sigv4.blood`, `protocol.blood` delegated -> consumes `blood-aws-sdk/aws/emulator` (`emulator-v0.2.0`).
- `bandage.toml` updated with strict per-package allowlists (0 boundary violations, 0.8% duplication).

### Optional Phase 1 follow-ups (deeper deduplication)

- Migrate `pkg/gateway/mqtt_server.blood` internals onto `blood-net/pkg/mqtt_broker` (`v0.5.0`).
- Migrate `pkg/rds/pg_wire.blood` + `pkg/gateway/pg_server.blood` onto `blood-sql/pkg/pg_wire` & `pg_server` (`v0.3.0`) and evaluate replacing `pkg/rds/pg_client.blood` with official Blood `pkg/pg`.
- Deduplicate `pkg/core/http1_wire.blood` (shared with `pkg/bench`) and `pkg/core/xml_writer.blood` / `query.blood` against `blood-net/pkg/docker` / `blood-aws-sdk/aws/emulator`.

## Phase 2 — DuckBlood ecosystem & remaining `adonm` repos (Next)

1. Reconcile `adonm/blood-aws` with `adonm/blood-aws-sdk` + `blood-data/pkg/iceberg_rest`.
2. Audit `blood-data/pkg/formats` against official Blood `parquet`, `arrow`, `csv`, `snappy`, `lz4`, `bitmap`.
3. Audit `blood-inet` vs community `blood_netip`, `blood-qr` vs `bqr`, `blood-xlsx` vs `Blood-Libs/xlsx`, `blood-mail`, `blood-stt`/`llama.blood`.
4. Update `duckblood` pinned revs once all upstream packages are settled and run full `duckblood` verification.
