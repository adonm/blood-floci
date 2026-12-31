---
title: Compatibility Scoreboard
description: Verified cross-SDK compatibility results across Java, Python, Node.js, Go, live PostgreSQL/PostGIS, and the Blood workspace.
icon: check
---

`blood-floci` is verified against upstream [floci-io/floci](https://github.com/floci-io/floci) `compatibility-tests/` across four official AWS SDKs plus live PostgreSQL 18.4 + PostGIS 3.6.4 `psql` E2E suites.

## Verification Matrix

| Suite | Result | Coverage Notes |
| --- | --- | --- |
| **Java (`sdk-test-java`, v0.2.0 parity wave)** | **263 / 263 (100%)** | All 36 target classes in `bsqlite` mode: S3 Tables & Iceberg Metadata, RDS/Aurora/DocDB/Neptune (Control Plane, JDBC, ForceSSL, IAM Token, Logical Replication, Member Creds, Storage/Subnets/Autoscaling, Zero-ETL, AWS Advanced JDBC Wrapper), CFN RDS Dynamic Refs & DDB Policies, DynamoDB (PartiQL, PITR/Backups, S3 Import/Export, Streams, Global Tables, Enhanced Client, Concurrency, Vector Search) |
| **Java (`sdk-test-java`, live Docker/Podman Postgres)** | **15 / 15 (100%)** | `RdsJdbcIntegrationTest`, `RdsForceSslIntegrationTest`, `RdsIamTokenIntegrationTest`, `RdsMemberCredentialsIntegrationTest` against real `postgres:17` over pure-Blood TLS 1.3 + SCRAM-SHA-256 proxy |
| **Live PostgreSQL 18.4 + PostGIS 3.6.4 (`psql`)** | **Verified E2E** | Native `postgis/postgis` container via rootless Podman: `sslmode=verify-full` TLS 1.3, `rds.force_ssl`, SigV4 `rds-db` IAM auth, `CREATE EXTENSION postgis`, `ST_Distance`, declarative `PARTITION BY RANGE`, `rds.logical_replication` + `pg_create_logical_replication_slot`, RDS Data API ACID transactions, and `SIGTERM` cleanup |
| **Python (`sdk-test-python`)** | **718 / 718 (100%)** | Full suite including all 14 live MQTT 3.1.1/5.0, Shadow, QoS 1 offline queue & LWT tests + 8/8 IAM enforcement & legacy `DynamoDB_20111205` |
| **Node.js (`sdk-test-node`)** | **507 / 507 (100%)** | Full 37/37 upstream suites on dual HTTP+`--tls` and full HTTPS+`--tls` (plus **486 / 486** plain HTTP non-TLS), including Kinesis HTTP/2 (`h2` & `h2c`), WebSockets (`ws://` & `wss://`), `@connections`, and `execute-api` subdomain routing |
| **Multi-SDK Smoke (`tests/sdk-smoke/`)** | **100% Pass** | Node.js (HTTP/1.1 + HTTPS TLS 1.3 + HTTP/2 `h2c`/`h2`), Python `boto3`, Go `aws-sdk-go-v2`, and AWS CLI v2 (plus optional Java SDK v2 in nightly `.github/workflows/compat.yml`) |
| **Container Parity (`tests/containers/`)** | **8 / 8 Engines** | Live Podman `valkey:8-alpine` RESP + `registry:2` OCI Distribution v2 push/pull plus MySQL, MariaDB, DocumentDB, Neptune, OpenSearch, and MSK parity with 0 leaked containers |
| **Terraform & AWS CDK E2E (`tests/iac/`)** | **100% Pass** | Terraform 1.17.1 18-resource / 10-service apply + AWS CLI/HTTP verify + destroy + AWS CDK `CDKToolkit` bootstrap, S3 asset publish, ChangeSet deploy/update, and destroy |
| **Go (`sdk-test-go`)** | **39 / 39 (100%)** | `TestIoT` (13/13), `TestS3*` (8/8), `TestGlue` (CBOR), `TestCognito*`, `TestLambda*`, `TestPipes`, `TestKinesis` including binary event-stream `SubscribeToShard`, and `TestRdsDataApiGoSdk*` (MySQL/PostgreSQL V1/V2) |
| **Blood Workspace** | **464 / 464 (100%)** | `336` pure VM tests (22 `caps: []` packages: unit, `verify` PBT/stateful models/`Spec.refine_out` proofs/mutation gates, `26` `@budget`, `23` VM fuzz roots) + `128` native tests (6 native packages: `110` fast fake-layer/refinement/container-parity/SDK-compat + `18` `@tag("slow")` live TCP/subprocess/Podman); `--guard`, `--asan`, `--tsan` clean; `38` `-O3` microbenchmarks across `13` packages; `blood check`, `blood lint` (0 warnings), `bandage audit` (0 new findings, `0.8%` duplication) |

## Service Coverage

- **153 AWS services** (`10,241` operations) via dedicated pure-Blood service packages plus the botocore-compiled (`1.43.108`) `pkg/universal` fallback engine.
- **6 AWS wire protocols:** JSON 1.0/1.1, Query XML, EC2 Query XML, REST-XML, REST-JSON, and Smithy RPC v2 CBOR.
- **Specialized stateful engines:** S3 (path + virtual-hosted, `aws-chunked`, multipart, checksums), DynamoDB (PartiQL, PITR, Streams, Global Tables, Transactions), SQS/SNS/EventBridge/Step Functions (ASL + JSONata), IAM/STS/KMS/Cognito/SSM/Secrets Manager, CloudFormation, API Gateway v1/v2, S3 Tables + Apache Iceberg REST, Kinesis (`SubscribeToShard` binary event stream), IoT Core + MQTT 3.1.1/5.0, and RDS/Aurora/DocumentDB/Neptune + RDS Data API.
