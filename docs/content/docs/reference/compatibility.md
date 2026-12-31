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
| **Node.js (`sdk-test-node`)** | **117 / 117 (v0.2.0)** | 11/11 suites (Neptune, S3 Tables, DynamoDB + conformance, CloudFormation, Secrets Manager, SSM, KMS, IAM, STS); 459/490 across full HTTP/1.1 & `--tls` suite |
| **Go (`sdk-test-go`)** | **39 / 39 (100%)** | `TestIoT` (13/13), `TestS3*` (8/8), `TestGlue` (CBOR), `TestCognito*`, `TestLambda*`, `TestPipes`, `TestKinesis` including binary event-stream `SubscribeToShard`, and `TestRdsDataApiGoSdk*` (MySQL/PostgreSQL V1/V2) |
| **Blood Workspace** | **457 / 457 (100%)** | `334` pure VM tests (22 `caps: []` packages: unit, `verify` PBT/stateful models/`Spec.refine_out` proofs/mutation gates, `26` `@budget`, `23` VM fuzz roots) + `123` native tests (6 native packages: `106` fast fake-layer/refinement/Memory-vs-WAL/SDK-compat + `17` `@tag("slow")` live TCP/subprocess/Podman); `--guard`, `--asan`, `--tsan` clean; `38` `-O3` microbenchmarks across `13` packages; `blood check`, `blood lint` (0 warnings), `bandage audit` (0 new findings) |

## Service Coverage

- **153 AWS services** (`10,241` operations) via dedicated pure-Blood service packages plus the botocore-compiled (`1.43.108`) `pkg/universal` fallback engine.
- **6 AWS wire protocols:** JSON 1.0/1.1, Query XML, EC2 Query XML, REST-XML, REST-JSON, and Smithy RPC v2 CBOR.
- **Specialized stateful engines:** S3 (path + virtual-hosted, `aws-chunked`, multipart, checksums), DynamoDB (PartiQL, PITR, Streams, Global Tables, Transactions), SQS/SNS/EventBridge/Step Functions (ASL + JSONata), IAM/STS/KMS/Cognito/SSM/Secrets Manager, CloudFormation, API Gateway v1/v2, S3 Tables + Apache Iceberg REST, Kinesis (`SubscribeToShard` binary event stream), IoT Core + MQTT 3.1.1/5.0, and RDS/Aurora/DocumentDB/Neptune + RDS Data API.
