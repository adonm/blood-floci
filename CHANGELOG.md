# Changelog

All notable changes to `blood-floci` are documented in this file.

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