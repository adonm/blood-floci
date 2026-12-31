# Blood ecosystem reorganization roadmap

Date: 2026-12-31
Status: Phase 1 in progress.

## Locked decisions

- Scope: blood-floci + DuckBlood ecosystem repos first (blood-aws, blood-data, blood-sql, blood-geo, blood-inet, blood-hnsw, blood-bm25, blood-xlsx, duckblood), then the remaining local adonm repos (mail, stt, llama, openpgp, qr, xlsx, woff, just, onnx, zuko).
- Start with blood-floci extraction into ecosystem/community packages.
- New monorepos approved: blood-net, blood-crypto, blood-font. Existing ecosystem repos receive domain fits.
- Target Blood toolchain: latest release (0.0.28).
- Pure caps:[] reusable cores; I/O/FFI isolated in optional adapter layers or narrow integration forks.
- Adopt std/first-party packages aggressively; narrow integration forks only where caps/APIs do not fit.
- AWS base: fork guizmaii-opensource/blood-aws as upstream base; integrate pure/server-side/emulator/S3Tables/cloud additions via narrow fork.
- Integration forks live under adonm GitHub; upstream PRs/issues are attempted.
- Break public APIs freely during extraction; independent semver per repo/package.
- Short generic package names: docker, mqtt, x509, asym, pg_wire, sql_dialect, jsonpath, aws.server, etc.
- Commit and push directly to main per repo; tag releases as phases complete; add BloodPkg metadata/READMEs.
- Verification per phase: fast smoke (blood check + targeted tests + build where applicable); full gates before final rollout.
- DuckBlood migration is last; keep its pinned revs stable until extracted packages are stable, then update pins once and verify.
- No special WIP to preserve.

## Overlaps in roadmap

1. AWS stack: blood-floci pkg/core + pkg/universal + pkg/s3tables + adonm/blood-aws vs guizmaii-opensource/blood-aws.
2. Crypto/X.509: floci_kms/asym, floci_edge/crypto_x509, floci_gateway/tls_ca vs std.crypto, pkg/crypto, pkg/tls. (blood-floci main already extracted internal pkg/crypto_prim; community blood-crypto carries standalone asym + x509.)
3. Postgres/SQL: floci_rds/pg_client, pg_wire, gateway/pg_server, rds/sql_engine vs official pkg/pg/bsqlite/sql + blood-sql. (main now has pkg/rds/sql_translate.blood + sql_catalog.blood for extraction.)
4. Iceberg/S3Tables: floci_s3tables vs blood-data/iceberg + blood-aws.
5. MQTT/Docker: floci_platform MQTT + gateway/mqtt_server, pkg/docker -> blood-net.
6. JSONPath/ASL: floci_stepfunctions/asl vs blood-data/formats/json_ops.
7. Data formats: blood-data/formats vs official parquet/arrow/csv/snappy/lz4/bitmap.
8. Later: blood-stt/llama GGUF/ONNX/speech, blood-mail/mail-parser/simciudev, blood-qr/bqr, blood-xlsx/Blood-Libs/xlsx, blood-inet/blood_netip.

## Phase 1 — blood-floci extraction (in progress)

Progress:
- [x] blood-net/pkg/docker extracted from blood-floci/pkg/docker, synced to latest 0.0.28 DockerEngine service layer + HTTP/1.1 wire codec, tested on Blood 0.0.28, released blood-net v0.1.0 -> v0.3.0.
- [x] blood-crypto/pkg/asym + pkg/x509 extracted (duplicate P-256 removed; x509 depends on asym), tested on Blood 0.0.28, released blood-crypto v0.1.0. Next: sync latest floci_crypto_prim additions (RS256/JWK helpers, verify tests).
- [x] blood-net/pkg/mqtt pure MQTT 3.1.1/5.0 codec + topic matcher extracted and synced to latest 0.0.28 contracts, released blood-net v0.2.0 -> v0.3.1. Broker extraction pending.
- [ ] blood-sql: pg_wire / pg_server / sql_dialect; official pkg/pg adoption.
- [ ] blood-aws: guizmaii fork + pure protocol/catalog/eventstream/SigV4 verify/server dispatch + S3Tables/cloud reconciliation.
- [ ] blood-data: JSONPath/JSONata + pure Iceberg metadata/REST helpers.
- [ ] blood-floci switch to extracted packages (main is now on Blood 0.0.28).
- [ ] blood-font monorepo scaffold (blood-woff + blood-font-raster).

Detailed steps:
1. blood-net/pkg/docker: standalone Docker/Podman Engine HTTP/1.1 client (wire codecs + client + reachability/reconcile + DockerEngine service/layer) with no floci_core dependency; generic labels/helpers.
2. blood-crypto: pkg/asym (bigint/DER/RSA/ECDSA) + pkg/x509 (X.509 CA/leaf/import/export/PEM/PKCS#8); reuse std.crypto/pkg/crypto; remove duplicate P-256.
3. blood-net/pkg/mqtt: MQTT 3.1.1/5.0 codec + broker from floci_platform + gateway/mqtt_server.
4. blood-sql: add pg_wire (PG v3 server protocol), pg_server relay, sql_dialect (PG/MySQL->SQLite translation); replace pg_client usage with official pkg/pg or narrow fork.
5. blood-aws: fork guizmaii-opensource/blood-aws; add pure AWS protocol/catalog/eventstream/SigV4 verification/server dispatch from floci_core + floci_universal; reconcile adonm/blood-aws S3Tables/cloud/SigV4.
6. blood-data: extract pure JSONPath/JSONata evaluator from stepfunctions/asl and pure Iceberg metadata/REST server helpers from floci_s3tables.
7. Update blood-floci to consume extracted packages; remove duplicated implementations; keep floci service behavior passing.

## Phase 2 — remaining local repos

- blood-stt / llama.blood: GGUF -> official pkg/gguf (extend/fork for quantized weights), ONNX -> blood-onnx + pkg/proto, Whisper -> phonema integration fork/decision.
- blood-mail: evaluate Blood-Libs/mail-parser and simciudev/blood-mail integration; keep IMAP/DeltaChat/Autocrypt unique.
- blood-qr vs B-Kingston/bqr; blood-xlsx vs Blood-Libs/xlsx; blood-openpgp AES modes; blood-woff + blood-font-raster in blood-font.
- blood-data formats vs official parquet/arrow/csv/snappy/lz4/bitmap; blood-inet vs blood_netip.

## Phase 3 — DuckBlood rollout

- Update duckblood pinned revs and tools/xtask/ecosystem.blood repo list if new repos are added.
- Run cross-repo xtask ecosystem verify (full gates before release).
- Tag releases + BloodPkg metadata + docs.
