---
title: Protocols & Listeners
description: 6-protocol AWS classifier, HTTP/1.1 + TLS 1.3 worker pool, lock-free Lambda callbacks, PostgreSQL v3 relay, and embedded MQTT broker.
icon: globe
---

`blood-floci` terminates three wire-protocol families natively in pure Blood without external proxies or C libraries: **AWS HTTP/1.1 + TLS 1.3** (`:4566`), **PostgreSQL v3 / TCP / TLS 1.3** (`:7000–7099`), and **IoT MQTT 3.1.1 / 5.0** (`:1883`).

## AWS HTTP/1.1 + TLS 1.3 Request Lifecycle

1. **Transport & Worker Offload (`pkg/gateway/server.blood`):** `http.BoundServer` (with optional `pkg/tls` TLS 1.3 via `tls.Tls` / `tls.Unaudited` using a pure-Blood local P-256 CA from `pkg/gateway/tls_ca.blood`) feeds requests into `http.WorkerPool` under `std.tasks.PoolTasks`. Because `pkg/http` currently matches explicit path templates, `server.blood` registers wildcard path depths `/{p1}` through `/{p1}/.../{p12}` across all 7 HTTP methods with `BodyPlan.Worker`.
2. **6-Protocol Classification (`pkg/core/protocol.blood`):** Inspects `X-Amz-Target`, `Content-Type`, `Authorization` (SigV4 signing service), `Host` (virtual-hosted S3 buckets and OpenSearch domains), `Action` query/form fields, and URL paths to classify every request into one of 6 AWS wire protocols:
   - `json` (AWS JSON 1.0 & 1.1 — DynamoDB, SQS, KMS, Secrets Manager, Step Functions, Cognito, EventBridge, etc.)
   - `query` (AWS Query XML — IAM, STS, SNS, SQS legacy, RDS, CloudFormation, CloudWatch)
   - `ec2` (EC2 Query XML)
   - `rest-xml` (S3, Route 53, CloudFront)
   - `rest-json` (Lambda, API Gateway v1/v2, S3 Tables / Iceberg REST, S3 Vectors, Kinesis, SES v2, ECR, OpenSearch, etc.)
   - `smithy-rpc-v2-cbor` (CloudWatch, Glue, and modern Smithy CBOR clients — transparently bridged via `cbor` ↔ JSON)
3. **IAM Gate (`pkg/gateway/iam_action_map.blood` + `pkg/iam`):** When `--iam-enforcement` is enabled, maps the classified service and operation to an IAM action + resource ARN and evaluates attached policies, explicit denies, and permissions boundaries before dispatch.
4. **Hub-and-Spoke Dispatch & Cross-Service Integrations (`pkg/gateway/orchestrator.blood`, `integrations.blood`):** `FlociGateway` holds all service states and mediates every cross-service trigger (S3/SNS/SQS/EventBridge → Lambda, API Gateway → Lambda/DynamoDB/SQS, CloudFormation → service CRUD, Step Functions `Task` → services, SSM → Secrets Manager, RDS → Secrets Manager).
5. **Lock-Free Lambda Callback Offload:** Most requests acquire `Shared<Mutex<FlociGateway>>` briefly during in-memory dispatch. Synchronous Lambda invocations use a three-phase handoff (`prepare_offloaded_lambda_invoke` under lock → `run_prepared_lambda_invoke` unlocked on a worker thread → `finish_offloaded_lambda_invoke` under lock) so user Lambda functions (process or container) can call back into S3, DynamoDB, SQS, or Secrets Manager on the same `blood-floci` port without deadlocking.

## Local P-256 CA & Multi-SAN TLS 1.3

When `--tls` is enabled (or when PostgreSQL/DocumentDB listeners accept TLS connections), `pkg/gateway/tls_ca.blood` generates an ephemeral pure-Blood P-256 Certificate Authority and leaf identities covering:

- `localhost`
- `host.docker.internal` (for Docker container callbacks)
- `host.containers.internal` (for rootless Podman container callbacks)

Clients and managed containers can fetch the PEM trust root from `GET /_floci/ca.pem`.

## Multi-Port RDS / Aurora PostgreSQL v3 Wire Server (`:7000–7099`)

![Pure-Blood PostgreSQL v3 TLS 1.3 and Dual-Backend RDS Pipeline](/blood-floci/assets/rds-pg-architecture.svg)

Each RDS/Aurora/DocumentDB/Neptune database binds a dedicated listener port in `:7000–7099` managed by `pkg/gateway/pg_server.blood` over `Shared<Mutex<PgRuntimeBridge>>`:

- **Embedded mode (`--rds-backend bsqlite`):** Parses PostgreSQL v3 wire frames (`pkg/rds/pg_wire.blood`), upgrades `SSLRequest` connections in-place to TLS 1.3, enforces `rds.force_ssl`, validates SigV4 `rds-db` IAM tokens and `rds_iam` rules, and executes translated SQL against embedded `bsqlite` (`pkg/rds/sql_engine.blood`).
- **Container mode (`--rds-backend docker|auto`):** Terminates client TLS 1.3, validates IAM/`rds_iam` tokens against `pg_auth_members`/`pg_authid`, authenticates to the real PostgreSQL container via pure-Blood RFC 7677 SCRAM-SHA-256 (`pkg/rds/pg_client.blood`), and splices raw full-duplex traffic. Non-PostgreSQL engines (MySQL, MariaDB, DocumentDB, Neptune) use `.RawTcp` or `.TlsTcp` bidirectional relay.

## Embedded IoT MQTT 3.1.1 / 5.0 Broker (`:1883`)

`pkg/gateway/mqtt_server.blood` runs a native TCP MQTT 3.1.1 and 5.0 broker on `:1883` (disable with `--mqtt-port 0`) backed by the pure codec and state engine in `pkg/platform`:

- Wildcard topic matching (`+` / `#`)
- QoS 0 and QoS 1 with offline session queuing
- Device Shadows (`$aws/things/<name>/shadow/*`)
- Retained messages and Last Will and Testament (LWT)
- IoT Topic Rules bridged into AWS services through `MqttGatewayBridge`
