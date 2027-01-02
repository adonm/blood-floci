# Changelog

All notable changes to `blood-floci` are documented in this file.

## [v0.6.0] - 2027-01-02

### Added
- **Strict AWS SigV4 Request Verification (`pkg/core`, `pkg/iam`, `pkg/s3`, `pkg/gateway`)**:
  - Opt-in `--sigv4-verify` (`FLOCI_SIGV4_VERIFY`) gateway gate verifying Authorization-header and presigned query signatures against IAM access keys, STS temporary session tokens, and repeatable static `--access-key AKID:SECRET` (`FLOCI_ACCESS_KEYS`) entries.
  - Enforces presigned URL expiration (`X-Amz-Date` + `X-Amz-Expires`), `x-amz-content-sha256` payload integrity (with `UNSIGNED-PAYLOAD` / streaming pass-through), S3 bucket public policy/ACL unsigned-read evaluation, and AWS-aligned `400`/`403` error codes (`AuthorizationHeaderMalformed`, `XAmzContentSHA256Mismatch`, `InvalidAccessKeyId`, `SignatureDoesNotMatch`, `AccessDenied`).
- **16-Way Sharded S3 Store & Lock-Free Read Cache (`pkg/gateway/s3_store.blood`)**:
  - Replaced single-mutex S3 state with 16 bucket-hashed shards and a per-shard bounded LRU read cache (invalidated on writes/deletes/resets), eliminating cross-bucket lock contention under parallel range-read workloads.
- **Test Harness & Static HTTP Controls (`pkg/gateway`)**:
  - Repeatable startup seeding flags: `--s3-bucket`, `--s3-versioned-bucket`, `--s3-public-bucket`, and `--s3-seed-dir BUCKET=PATH` (plus `FLOCI_S3_*` env vars).
  - Static HTTP directory mount `--http-dir PATH` / `--http-dir-prefix PREFIX` (default `/http-dir`) with O(1) `stat` + ranged `read_exact_at` `GET`/`HEAD`/suffix/`416` responses, traversal rejection, and `text/html` `404` headers.
  - Traffic shaping (`--ttfb-ms`, `--bandwidth-mbps`) and lock-free request/cache telemetry at `GET /_floci/stats` and `POST /_floci/stats/reset`.
## [v0.5.2] - 2027-01-02

### Fixed
- **Correctness & Fault Atomicity (`pkg/rds`, `pkg/gateway`, `pkg/cloudformation`, `pkg/cloudwatch`, `pkg/stepfunctions`)**:
  - Fixed swapped error code/message arguments in RDS error envelopes, made RDS restore/PITR/read-replica atomic when snapshot restore fails, propagated Docker credential/logical-replication sync errors without mutating live state, and eliminated live role password mutation in the RDS IAM proxy.
  - Fixed ECS `RunTask`/`StartTask` container launch failure handling to report structured `failures`, clean up failed platform tasks, and avoid silently reporting missing containers.
  - Routed API Gateway AWS service integrations through shared gateway dispatch so cross-service side effects and persistence run consistently.
  - Added CloudFormation action rollback/compensation on failure in `execute_cfn_actions` to prevent leaked partial resources.
  - Propagated `CallerContext.partition` accurately in CloudWatch Logs ingestion and made Step Functions `asl_string_matches` zero-allocation (`@budget(max_heap_allocs: 0)`).
- **AWS SDK & Compatibility Parity (`pkg/s3`, `pkg/sqs`, `pkg/iam`, `pkg/edge`, `pkg/apigateway`, `pkg/gateway`)**:
  - Added S3 `partNumber` byte-range selection with `x-amz-mp-parts-count` and strict `x-amz-tagging` header validation.
  - Added SQS `StartMessageMoveTask` / `ListMessageMoveTasks`, strict FIFO batch parameter validation, and AWS-aligned `InvalidAttributeValue` / standard-queue `MessageDeduplicationId` errors.
  - Added IAM SAML identity provider CRUD (`CreateSAMLProvider`, `GetSAMLProvider`, `DeleteSAMLProvider`, `ListSAMLProviders`), STS `GetSessionToken` 3600s default duration, and SAML XML XPath transform rejection.
  - Aligned `/_aws/ses` and `/_floci/ses/messages` inspection with oldest-first ordering, `id`/`email` filters, and `DELETE` (`200`) semantics; accepted string `IdentitySource` and PascalCase fields in API Gateway v2 `CreateAuthorizer`.

### Performance
- **Universal Catalog & Routing (`pkg/universal`, `pkg/core`)**: Split embedded botocore catalog blobs by service (removing ~24 MiB eager RSS floor; **16.2 MiB** idle RSS, **4.87 ms** cold start), eliminated per-request `ServiceSpec`/`OpSpec` deep clones via index/borrow lookups, precomputed REST templates, moved owned headers, and added streaming CBOR / reduced-copy XML paths.
- **Hot-Path Allocations (`pkg/iam`, `pkg/dynamodb`, `pkg/s3`, `pkg/sqs`, `pkg/cloudwatch`, `pkg/storage`)**: Added parsed IAM policy document caching (`bench_iam_evaluate_cached_allow` **399 ns** vs 638 ns uncached) and zero-allocation escaped glob/condition matching; pre-parsed DynamoDB `ProjectionExpression` once per Query/Scan; removed O(n) prefix clones and redundant sorts in S3 listing plus zero-alloc bucket validation; moved SQS send bodies/attributes with zero-alloc queue URL parsing and pre-parsed `RedrivePolicy`; precomputed CloudWatch `ListMetrics` sort keys; added owned puts and per-service entity hash tracking in `pkg/storage`.
- **Gateway Fast Paths & Lock Hygiene (`pkg/gateway`)**: Precomputed `GatewaySettings` / `ServiceEnableFilter` with atomic SQS ESM and Pipe pump flags, moved ECS Docker I/O outside state locks, and switched raw HTTP header parsing to span slicing (`bench_gateway_aws_to_http_response` **55.7 ns**).
- **Tightened `@budget` Contracts**: Ratcheted allocation budgets across IAM, S3, SQS, SNS, EventBridge, RDS, Step Functions, and Universal; expanded workspace verification from **504 → 549 tests** (404 pure VM/guard + 145 native, ASan/TSan clean).

### Changed
- **API Design, Encapsulation & SSOT**: Eliminated dual-source state drift across IAM policy default version, S3 `ObjectVersion.is_latest` and typed CORS rules, SQS `RedrivePolicy` / `is_fifo()`, DynamoDB `TableRef`, and `Option<RdsBackendMode>`; added declarative `ServiceSlot` lifecycle/persistence/reset registry, backend config and 14-type CloudFormation resource descriptor tables, unified CloudFormation plan evaluation/classification/commit pipeline, encapsulated container hooks, service-owned accessors, typed S3/SQS/IAM internal seams, and decomposed gateway dispatch routers.
- **Simplification & Code Quality**: Deleted dead RDS/core/MQTT passthrough wrappers, consolidated empty REST responses (`ok_rest_empty`), platform/edge DTO wrappers, IAM policy statement helpers, and XML tag extraction, split IoT Core handlers, and maintained **0 `blood lint` warnings/errors** and **0.0% Bandage duplication**.
## [v0.5.1] - 2027-01-01

### Performance
- **SQS Hot Path (`pkg/sqs`)**: Eliminated O(M) full-queue cloning on send/receive/delete/purge via in-place `secure_map_modify_str` and a zero-allocation `sweep_expired_messages` fast path — **`bench_sqs_send_message` 24.4× faster** (`15,025 → 616.7 ns`), `bench_sqs_send_receive_delete` **1.81× faster**, `bench_sqs_receive_json` **1.38× faster**.
- **DynamoDB Hot Path (`pkg/dynamodb`)**: Eliminated 3× O(N) full-table clones on `PutItem` and 1× on `GetItem` via `get_view_str` + in-place `secure_map_modify_str` + lightweight CDC metadata capture; added single-pass item size/depth validation, direct `.Object` JSON decoding with inline `.N` normalization, 2-key fast paths, and precomputed-CRC32 empty `{}` response — **`bench_dynamodb_put_item` 5.07× faster** (`3,043.7 → 599.8 ns`), **`bench_dynamodb_get_item` 2.70× faster** (`2,187.3 → 811.1 ns`), **`bench_dynamodb_query` 1.67× faster** (`35,470 → 21,274 ns`).
- **S3 Hot Path (`pkg/s3`)**: Computed SHA-256 and CRC32 lazily (reusing validated upload digests when present while keeping eager MD5 `ETag`), skipped redundant body clones and precondition lookups when headers are absent, and mutated buckets/unversioned overwrites in place — **`bench_s3_put_object` 3.06× faster** (`1,254.2 → 410.5 ns`), **`bench_s3_get_object` 2.59× faster** (`337.3 → 130.1 ns`).
- **Gateway & Core Dispatch (`pkg/gateway`, `pkg/core`)**: Eliminated duplicate `claim_protocol` calls, 3× per-request body clones (`to_emul_req` + `mux_server` move handoff), duplicate `g.config()` clones, empty-query parsing, and `g.store` mutex locks in Memory mode and on read-only DynamoDB/SQS operations.

### Added
- **100% Workspace Fuzzing (26/26 Packages)**: Added the final 2 fuzz suites in `pkg/storage/verify_tests.blood` (Hybrid/WAL/blob GC differential fuzz) and `pkg/bench/verify_tests.blood` (MQTT codec, `/proc` parser, and latency stats fuzz).
- **Expanded `@budget` Allocation Contracts**: Added `@budget` hot-path test wrappers across 11 packages (`storage`, `bench`, `sns`, `kms`, `eventbridge`, `ssm`, `cognito`, `stepfunctions`, `s3tables`, `streaming`, `secretsmanager`), expanding the suite from **491 → 504 tests** (504/504 VM & native passing).

### Changed
- **Pass-3 Consolidation & Code Quality**: Reduced production code across `pkg/apigateway` (-423 LOC via generic v1/v2 CRUD/subresource dispatchers), `pkg/lambda` (-104 LOC), `pkg/iam` (-96 LOC), and `pkg/gateway` container/CFN helpers (`71,507 → 71,337` prod LOC); eliminated **21** pre-existing Bandage findings (down to **0.0% duplication**), split high-complexity handlers in `pkg/ec2` and `pkg/platform`, moved `pkg/s3tables` test-only helpers into tests, and cleaned `unused_needs`, `needless_clone`, `unmarked_copy`, `trivial_alias`, and `enum_none_variant` lint advice.

## [v0.5.0] - 2027-01-01

### Added
- **Cross-Package Property, Fuzz & `@budget` Verification**:
  - Added VM fuzz tests for `pkg/gateway` (HTTP parsing / SigV4 / routing), `pkg/rds` (PostgreSQL v3 wire protocol), and `pkg/lambda` (ARN / qualifier / invoke parsing).
  - Deepened stateful `verify.spec` models in `pkg/dynamodb` (PutItem/UpdateItem/DeleteItem + Query/Scan/GSI consistency + mutation gate) and `pkg/ec2` (VPC/Subnet/ENI/EIP referential integrity).
  - Added `@budget` allocation wrappers in `pkg/ec2` and `pkg/lambda`; upgraded 174 test assertions to Blood `0.0.30` `std.r#test.assert_contains` / `assert_ne` / `assert_close`.
- **Shared `floci_core` Helpers (`pkg/core`)**: Added `json_wrap_str`, `ok_amz10_wrap`, `ok_amz11_wrap`, `ok_rest_wrap`, `split_path_segments`, `sorted_map_entries`, `sorted_map_collect`, `sorted_nested_tags`, `bytes_clone`, `bytes_slice_to_vec`, `parse_u64_opt`, `find_byte_from`, `json_decode_bytes_or_default`, `json_decode_body_or_default`, `entity_record`, `XmlWriter.to_xml_ns`, `map_vec`, `filtered_sorted`, and `filtered_page`; pruned unused legacy helpers.

### Changed
- **Blood `0.0.30` Upgrade**: Updated `workspace.blood`, `package.lock` (15 first-party Blood packages), `mise.toml`, and CI/release workflows to `0.0.30`; migrated `pkg/gateway/metrics.blood` to the unified generic `metrics.Registry.register(...)` API; replaced manual polling sleeps in `pkg/gateway` tests with `std.r#test.wait_until`; adopted zero-allocation `std.enc.base64_decoded_len`.
- **Second-Pass Codebase Consolidation (-6.4% from `v0.4.0`)**: Reduced workspace LOC from **95,165 → 89,092 (-6,073 LOC)** — **-57.1%** vs the pre-halving `207,661` LOC baseline — without breaking public APIs, wire/snapshot compatibility, or tests (**491/491** VM and native tests passing, 0 lint warnings/errors, 0 new Bandage findings):
  - `pkg/rds` **-1,486 (-19.1%)**: `@derive(floci_core.AwsQuery)` request DTOs across clusters/proxies/snapshots/instances/groups, shared XML envelope helpers, deduplicated lookup/lifecycle/record emission.
  - `pkg/cloudformation` **-840 (-34.7%)**: unified Query/form parsing via `query_and_form`, derived request DTOs, consolidated stack/change-set/template/evaluator helpers.
  - `pkg/platform` **-819 (-14.5%)**: derived Redshift/ElastiCache query DTOs, shared scope/DTO/tag/list helpers across Glue, Config, IoT, ECS/EKS, ECR, AppConfig, S3 Vectors.
  - `pkg/edge` **-547 (-21.4%)** and `pkg/ec2` **-174**: derived SES v1/EC2 query DTOs, 12 manual `AwsXml` impls replaced with `@derive(floci_core.AwsXml)` + compact XML helpers, deduplicated Route53/CloudFront/Resolver/ACM responses.
  - `pkg/cloudwatch` **-407 (-15.8%)**, `pkg/eventbridge` **-109**, `pkg/s3tables` **-159**, `pkg/streaming` **-227**, `pkg/kms` **-118**, `pkg/secretsmanager` **-106**, `pkg/cognito` **-66**, `pkg/bench` **-41**, `pkg/ssm` **-41**, and **-84** across `sqs`/`sns`/`stepfunctions`/`universal`.
  - Deduplicated bloated example tests across 20 packages (**-734 test LOC**, all 491 tests preserved) and consolidated duplicate `map_vec` / `filtered_sorted` / `filtered_page` helpers into `floci_core`.

## [v0.4.0] - 2027-01-01

### Added
- **Blood 0.0.28 & Architecture Waves 1–4**:
  - **Track B1 (Safety & Seams)**: Adopted `std.SecureMap`, linear runtime ownership, request arenas, formal `requires`/`ensures` contracts, and service seams.
  - **Track B2 (Concurrency & Routing)**: Sharded gateway locks, structured tasks for PostgreSQL/MQTT servers, and removed the 12-segment router limit.
  - **Track B3 (Storage & Performance)**: Added per-entity KV persistence, external S3 blob storage, `@cold` paths, `@derive(std.SoA)`, and `blood profile` allocation ratchets.
  - **Track B5 (Verification & Sanitizers)**: Expanded `verify.Model`/`Sut` refinement proofs (`Spec.refine_out`), mutation gates, and `--guard`/`--asan`/`--tsan` sanitizer CI gates across all packages.
  - **Wave 4 (Multi-SDK & Ecosystem Parity)**: Reached **100%** `sdk-test-node` parity across HTTP/1.1, HTTP/2, WebSockets, and TLS; added container parity, multi-SDK smoke (Node, Python, Go, Java, AWS CLI), Terraform/CDK IaC E2E suites, and nightly compat CI.
- **Compile-Time AWS Protocol Derives (`pkg/core`)**: Added `@derive(floci_core.AwsXml)`, `@derive(floci_core.AwsQuery)`, and `@derive(floci_core.AwsCbor)` plus unified `floci_core` pagination, tag CRUD, wire-response, snapshot, and test helpers.

### Changed
- **Ecosystem Library Unification**: Replaced local crypto, Docker, MQTT, JSONPath, Iceberg REST, SQL dialect, PG wire, and AWS emulator shims with shared pure-Blood ecosystem packages (`blood-crypto`, `blood-net/pkg/docker`, `blood-net/mqtt`, `blood-data/jsonpath`, `blood-data/iceberg_rest`, `blood-aws-sdk/aws.emulator`, `blood-sql/sql_dialect`), streamlining the workspace from 28 to 26 packages.
- **Codebase Halving (-54.2% LOC)**: Refactored all 26 workspace packages from **207,661 → 95,165 LOC (-112,496 LOC)** via compile-time protocol derives, direct `@derive(std.Json, std.Draw)` snapshots, effectful `fails { floci_core.AwsError }` + `?` propagation, and shared helpers while preserving all **485/485** VM & native tests, 22 VM fuzzers, formal models, mutation gates, and `@budget` contracts.

### Fixed
- Updated CI, Release, and `mise.toml` test targets to drop removed `pkg/docker` and `pkg/crypto_prim` packages and restored zero-warning `blood lint` cleanliness.

## [v0.3.2] - 2026-12-30

### Added
- **Kinesis `SubscribeToShard` Binary Event Stream (`pkg/streaming`)**: Added `SubscribeToShard` with CRC32-verified AWS binary event-stream framing (`initial-response` + `SubscribeToShardEvent`), records/continuation sequence numbers, child shards, and empty-shard support, completing the upstream Go SDK compatibility suite.

### Fixed
- **RDS Data API Go SDK Compatibility (`pkg/rds`)**: Matched upstream Floci behavior — Data API execution no longer requires the `EnableHttpEndpoint` metadata flag, empty `parameterSets` execute nothing, MySQL `generatedFields` only report columns with `AUTO_INCREMENT`/`SERIAL`, timestamps trim trailing fractional zeros, and unsupported PostgreSQL result types (`INTERVAL`, `MONEY`, geometric types) return `UnsupportedResultException`.

## [v0.3.1] - 2026-12-30

### Added
- **Pure-Blood Formal Verification, Property Testing, Mutation Gates, & VM Fuzzing (`verify` v0.0.26)**:
  - Wired `verify` into 13 workspace packages (`core`, `storage`, `s3`, `sqs`, `dynamodb`, `iam`, `kms`, `ssm`, `sns`, `eventbridge`, `stepfunctions`, `platform`, `gateway`) with property-based tests, `@budget` allocation contracts, and **12 coverage-guided VM fuzz roots** (`mise run test-fuzz`).
  - Added exhaustive stateful `verify.Model`/`Sut` exploration, conformance, and `verify.breaks` fail-first mutation gates for **Storage** (27 states, Memory-vs-WAL `MemFs` differential), **S3** (59 states), **SQS** (43 states), **DynamoDB** (17 states, atomic `TransactWriteItems` rollback), **IAM** (16 states, Explicit Deny > Allow + PermissionsBoundary), and **IoT Core** (27 states).
- **Gateway Differential Verification & Cross-SDK Wire Compatibility Suite**:
  - Added randomized Memory-vs-WAL `FlociGateway` differential verification (`pkg/gateway/verify_tests.blood`) with midpoint flush/close/reopen on `std.sys.MemFs`.
  - Ported 7 SigV4 & live loopback TCP/MQTT/PGv3 cross-SDK wire compatibility suites (`pkg/gateway/sdk_compat_tests.blood`).
- **Pure-Blood Benchmark Runner (`pkg/bench`, `floci_bench`) & Microbenchmarks**:
  - Replaced Python `benchmarks/bench_vs_floci.py` with the 27th workspace package `pkg/bench` (`floci_bench`), implementing persistent HTTP/1.1 keep-alive + SigV4 + MQTT 3.1.1 concurrent workloads, cold-start timing, `/proc/<pid>/status` RSS/HWM reporting, and 12 native unit/mock-server tests.
  - Added 15 new `-O3` microbenchmarks across `storage`, `s3`, `sqs`, `dynamodb`, and `iam` (**20** total across 7 packages via `mise run bench-micro`).

### Fixed
- **EventBridge Pattern Suffix Matching (`pkg/eventbridge/pattern.blood`)**: Fixed a UTF-8 char-boundary slicing panic in `ends_with_ascii_ci` on multi-byte inputs uncovered by coverage-guided VM fuzzing.

### Changed
- Upgraded `pkg/docker`, `pkg/lambda`, and `pkg/gateway` tests to capability fake layers (`MemFs`, `Clock.Test`, `Env.Test`, `Stdio.Capture`, `Process.Test`, `Random.Fixed`), linear `TempDir`, and a pure-Blood `AF_UNIX` mock server thread (removing `.Process` from `floci_docker` `test_caps`).
- Split native tests into fast (`--skip-tag slow`: 68 tests) and full (84 tests, 16 `@tag("slow")`) lanes; expanded workspace suite to **366/366 tests** (282 pure VM + 84 native I/O) with Bandage `floci_bench` boundary enforcement and CI fuzzing/benchmark checks.

## [v0.3.0] - 2026-12-30

### Added
- **Opt-In Docker / Podman Container Backends Across AWS Services (`--docker-backends native|docker|auto`)**:
  - Preserves the zero-container pure-Blood default (`native` / `bsqlite`) while adding an umbrella `--docker-backends` flag plus granular per-service `--<svc>-backend` and image overrides for every container-capable AWS service.
  - **Lambda Container Runtime & Lock-Free `WorkerPool` Callbacks (`pkg/lambda`, `pkg/gateway`)**:
    - Full runtime-to-image mapping (`python3.*`, `nodejs*`, `provided*`, `java*`, `go*`, `dotnet*`, `ruby*`), `PackageType=Image`, warm RIE container pool (`--lambda-warm-pool`) with LRU eviction & invalidation on update/delete, and a pure-Blood Lambda Runtime Interface API (`AWS_LAMBDA_RUNTIME_API`).
    - `http.WorkerPool` request offload under `std.tasks.PoolTasks` with lock-free Lambda execution (`prepare_http_invoke` / `run_prepared_lambda_invoke` / `finish_http_invoke`), allowing synchronous process and container Lambdas to call back into S3, SQS, DynamoDB, and other services on the same `blood-floci` server without deadlocking.
  - **Multi-Engine RDS, Aurora, DocumentDB & Neptune (`pkg/rds`, `pkg/gateway/pg_server.blood`)**:
    - Extended `--rds-backend docker|auto` beyond PostgreSQL/PostGIS to **MySQL** (`mysql:8.4`), **MariaDB** (`mariadb:11`), **DocumentDB** (`mongo:7`), and **Neptune** (`tinkerpop/gremlin-server:3.7`), backed by generic `.RawTcp` and `.TlsTcp` full-duplex bidirectional relay listeners.
  - **Stateful Data Services (`pkg/gateway/docker_containers.blood`)**:
    - **ElastiCache & MemoryDB** (`--elasticache-backend`, Valkey/Redis + Memcached), **ECR** (`--ecr-backend`, `registry:2` + `/v2/...` OCI Distribution reverse proxy & tag sync), **OpenSearch** (`--opensearch-backend`, single-node + `<domain>.<region>.opensearch.localhost` host-header proxy), **MSK** (`--msk-backend`, Redpanda Kafka broker), and **Amazon MQ** (`--mq-backend`, RabbitMQ).
  - **Compute & Query Runners (`pkg/gateway/docker_compute.blood`)**:
    - **ECS** (`--ecs-backend`, `RunTask`/`DescribeTasks`/`StopTask` + `awslogs` CloudWatch ingestion), **AWS Batch** (`--batch-backend`, `SubmitJob`/`DescribeJobs`/`TerminateJob` + `/aws/batch/job` logs), **AWS CodeBuild** (`--codebuild-backend`, YAML buildspec runner + S3 source staging + `/aws/codebuild/<project>` logs), and **Athena** (`--athena-backend`, DuckDB SQL execution over staged S3 buckets with CSV output to S3).
  - **Shared Engine Primitives & Control Plane (`pkg/docker`, `pkg/gateway/control_plane.blood`)**:
    - Added `pkg/docker/http_client.blood`, `reachability.blood`, and `reconcile.blood` for short-name image qualification & auto-pull, TCP/HTTP readiness probes, container-to-host reachability (`--docker-host-alias`, `ExtraHosts`, multi-SAN local CA export), startup orphan cleanup (`--no-docker-reconcile`), `GET /_floci/containers` diagnostics, and deterministic teardown on shutdown and `POST /_floci/state/reset`.

### Changed
- Expanded Bandage `floci_docker` boundary to `["floci_lambda", "floci_rds", "floci_gateway"]` with `pkg/docker` capabilities `[.Net, .Clock]`.
- Expanded workspace test suite to **284/284 tests** (228 pure VM + 56 native I/O, including live Podman E2E tests for Batch, CodeBuild, ECS, Lambda `PackageType=Image`, RDS PostgreSQL 17, orphan-free teardown, and live `WorkerPool` Lambda-to-S3 callback).

## [v0.2.0] - 2026-12-30

### Added
- **Pure-Blood Docker / Podman PostgreSQL Backend (`--rds-backend docker|auto`, `--rds-postgres-image`)**:
  - New `pkg/docker` (`caps: [Net]`) shared HTTP/1.1 Engine API client over `AF_UNIX` and TCP with automatic rootless Podman (`$XDG_RUNTIME_DIR/podman/podman.sock`) and Docker (`/var/run/docker.sock`) discovery, port bindings, `inspect`, `exec`, `pull`, `restart`, `logs`, and Bandage boundary isolation (`only_from = ["floci_lambda", "floci_rds"]`).
  - Pure-Blood PostgreSQL v3 wire client (`pkg/rds/pg_client.blood`) implementing Cleartext, MD5, and **RFC 5802 / RFC 7677 SCRAM-SHA-256** authentication, Simple & Extended Query execution, and raw socket handoff.
  - Full-duplex TLS 1.3 auth-intercepting PG v3 relay proxy (`pkg/gateway/pg_server.blood`) enforcing `rds.force_ssl`, SigV4 `rds-db` IAM tokens, and `rds_iam` PAM role-lending handover against `pg_auth_members`/`pg_authid` — enabling native **PostGIS**, **declarative partitioning**, **logical replication** (`wal_level` toggle + container restart), `pg_dump` snapshot/restore, real ACID RDS Data API transactions, and deterministic `SIGTERM` container cleanup.
- **RDS, Aurora, DocumentDB & Neptune + Embedded `bsqlite` + RDS Data API (`pkg/rds`)**:
  - Full Query XML control plane for RDS DB instances, Aurora clusters, DocumentDB, Neptune, parameter groups, subnet groups, snapshots, managed Secrets Manager master passwords, Zero-ETL integrations, and AWS Advanced JDBC Wrapper metadata.
  - Live multi-port TCP + TLS 1.3 PostgreSQL v3 listener (`:7000–7099`) backed by embedded zero-dep `bsqlite` by default, plus full RDS Data API (`ExecuteStatement`, `BatchExecuteStatement`, `BeginTransaction`, `CommitTransaction`, `RollbackTransaction`).
- **S3 Tables & Apache Iceberg REST Catalog (`pkg/s3tables`)**:
  - Dedicated pure (`caps: []`) S3 Tables control plane (table buckets, namespaces, tables, policies, maintenance, encryption) and Apache Iceberg REST Catalog (`/iceberg/v1/*`) with metadata snapshots, schema/partition/sort evolution, and atomic commit conflict detection.
- **Full DynamoDB Parity (`pkg/dynamodb`)**:
  - Added PartiQL parser & executor (`ExecuteStatement`, `BatchExecuteStatement`, `ExecuteTransaction`), Point-in-Time Recovery (PITR) & Backups, S3 Import/Export (`ImportTable`, `ExportTableToPointInTime`), Kinesis Streaming Destinations, Global Tables, Resource-Based Policies, Enhanced Client & Concurrency support, and Vector Search.
- **CloudFormation & Cross-Service Integrations**:
  - Added CloudFormation dynamic `{{resolve:secretsmanager:...}}` references for RDS and DynamoDB resource policy orchestration.

### Changed
- Expanded workspace from 23 to **26 Bandage-enforced Blood packages** (21 pure `caps: []` VM-tested packages + 5 I/O-isolated packages; 271/271 tests passing).
- Updated CI, Release, and `mise.toml` test matrices to execute all 21 pure VM and 5 native packages across `linux-x86_64`, `linux-arm64`, and `macos-arm64`.
- Refreshed architecture, RDS/PostgreSQL dual-backend pipeline, and benchmark diagrams (`v0.2.0`: 25.5 MiB binary, 15.3 ms cold start, 40.3 MiB peak RAM, outperforming upstream Floci v2.7.0 across all 5 AWS workloads).

## [v0.1.0] - 2026-12-30

### Added
- Initial public release of `blood-floci`: single pure-Blood native binary covering 152 AWS services (10,186 operations), 6 AWS wire protocols, embedded MQTT 3.1.1/5.0 broker, native TLS 1.3 with local P-256 CA, pure-Blood `KvDb` LSM WAL persistence, IAM policy enforcement, and native/Docker Lambda execution.
- Drop-in CLI (`blood-floci`, `blood-floci env`, `floci-aws` alias, LocalStack env var compatibility), SHA-256 verified POSIX installer (`scripts/install.sh`), `mise` support, Sigstore build provenance attestations, and multi-arch GHCR OCI images.