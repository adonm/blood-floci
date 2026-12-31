---
title: Package Graph & Capabilities
description: All 27 Blood workspace packages, capability ceilings, external dependencies, and Bandage isolation boundaries.
icon: folder
---

`blood-floci` organizes its `27` workspace packages into three strict tiers enforced both by the Blood compiler (`package.blood` `caps` + `workspace.blood` `Grant`) and by `bandage.toml`.

![blood-floci Capability-Isolated Architecture](/blood-floci/assets/architecture.svg)

## Tier 1 — Pure Foundation & AWS Service Packages (`21` packages, `caps: []`)

Every pure service package depends solely on `floci_core` (plus an optional pure codec dep: `cbor`, `xml`, `yaml`, or `regex`). None can perform host I/O or import sibling service packages; all 21 run on Blood's fast deterministic VM lane.

| Package | LOC | External Deps | `verify` | Responsibility |
| --- | ---: | --- | :---: | --- |
| `floci_core` | 4,072 | `xml`, `cbor` | Yes | 6-protocol classifier, JSON↔CBOR bridge, SigV4/SigV2, XML/JSON/Query codecs, service catalog, config |
| `floci_dynamodb` | 19,631 | — | Yes | DynamoDB + legacy `20111205`, GSIs/LSIs, expressions, `Transact*`, PartiQL, PITR/Backups, Streams, S3 Import/Export, Global Tables, Vector Search |
| `floci_platform` | 17,414 | — | Yes | IoT Core + Data Plane (shadows, certs, rules, MQTT 3.1.1/5.0 codec), S3 Vectors, Glue, Resource Groups, SageMaker, container specs |
| `floci_ec2` | 14,205 | — | — | VPCs, subnets, route tables, SGs, instances, AMIs, EBS, ENIs, Auto Scaling, ELB/ELBv2, ECR, ECS, EKS |
| `floci_apigateway` | 10,553 | — | — | API Gateway REST v1 (stages, deployments, models, authorizers, OpenAPI) + HTTP/WebSocket v2 |
| `floci_edge` | 9,128 | — | — | ACM (pure-Blood X.509v3/DER/P-256), Route 53 & Resolver, CloudFront & KeyValueStore, SES v1/v2 |
| `floci_iam` | 7,510 | — | Yes | STS (`GetCallerIdentity`, `AssumeRole*`, `GetSessionToken`), IAM CRUD, managed policies, policy evaluation & simulation |
| `floci_cognito` | 7,435 | — | — | User & Identity Pools, pure-Blood RS256 JWTs, JWKS/OIDC discovery, `/oauth2/token`, federated IDPs, MFA |
| `floci_stepfunctions` | 7,260 | — | Yes | STANDARD/EXPRESS state machines, ASL executor, JSONPath & JSONata |
| `floci_cloudwatch` | 7,065 | `cbor` | — | CloudWatch Metrics (Query XML, JSON 1.0, Smithy CBOR) + Logs (`FilterLogEvents`, metric/subscription filters), alarms, dashboards |
| `floci_cloudformation` | 6,085 | `yaml` | — | YAML/JSON template parser, intrinsics, `{{resolve:secretsmanager:...}}` dynamic refs, change sets, stack sets |
| `floci_s3tables` | 6,049 | — | — | S3 Tables control plane + Apache Iceberg REST Catalog (`/iceberg/v1/*`) with atomic commit conflict detection |
| `floci_s3` | 5,927 | — | Yes | Path & virtual-hosted routing, `aws-chunked`, ranges, ETags, versioning, multipart + checksums, CORS, notifications |
| `floci_streaming` | 5,910 | — | — | Kinesis Data Streams (`PutRecord*`, `GetRecords`, fan-out `SubscribeToShard` binary event stream), Firehose, Analytics v2 |
| `floci_kms` | 5,058 | — | Yes | AES-256-GCM (AAD `EncryptionContext`), HMAC, RSA-2048/3072/4096, ECDSA P-256/P-384/P-521/secp256k1, Ed25519, XKS |
| `floci_sqs` | 4,042 | — | Yes | Dual-protocol (JSON 1.0 + Query XML), binary `MD5OfMessageAttributes`, FIFO dedup/ordering, visibility, DLQ redrive |
| `floci_universal` | 4,020 | `cbor` | — | Botocore-compiled (`1.43.108`) universal engine covering **152 AWS services** / **10,186 operations** across all 6 wire protocols |
| `floci_sns` | 3,568 | — | Yes | Standard & `.fifo` topics/subscriptions, `FilterPolicy` engine, raw vs JSON delivery, `PublishBatch` |
| `floci_eventbridge` | 2,910 | — | Yes | Buses, rules, pattern matcher (`prefix`/`suffix`/`numeric`/`exists`/`anything-but`/`cidr`), transformers, Scheduler, Pipes |
| `floci_secretsmanager` | 2,182 | — | — | Secret lifecycle, staging labels, soft-delete/restore, `GetRandomPassword`, `BatchGetSecretValue`, RDS managed secrets |
| `floci_ssm` | 2,016 | `regex` | Yes | Parameter Store (`String`, `StringList`, `SecureString`), versions/labels, `AllowedPattern`, Secrets Manager refs |

## Tier 2 — Capability-Isolated I/O Adapters (`4` packages)

| Package | LOC | `caps` | Deps | Responsibility |
| --- | ---: | --- | --- | --- |
| `floci_docker` | 1,766 | `[.Net, .Clock]` | `floci_core` | Pure-Blood Docker & rootless Podman HTTP/1.1 Engine API client over `AF_UNIX`/TCP (`inspect`, `exec`, `pull`, `restart`, `logs`, reachability, orphan reconciliation) |
| `floci_storage` | 916 | `[.Fs, .Clock]` | `floci_core`, `kv` | `StateStore` abstraction over in-memory map and crash-safe `kv.KvDb` LSM WAL (`verify` differential tested) |
| `floci_lambda` | 10,546 | `[.Fs, .Process, .Clock, .Random, .Net]` | `floci_core`, `floci_docker`, `zip` | ZIP extraction, native process runner (Python/Node/shell), warm Docker/Podman RIE pool, pure-Blood Runtime Interface API, async destinations |
| `floci_rds` | 19,767 | `[.Clock, .Fs, .Net, .Random, .Stdio]` | `floci_core`, `floci_docker`, `bsqlite` | RDS/Aurora/DocumentDB/Neptune control planes, RDS Data API, PG v3 wire/SCRAM-SHA-256 client, embedded `bsqlite` + PG/MySQL dialect translator, live Docker/Podman DB backends |

:::tip[bsqlite .Random capability in Blood 0.0.28]
In Blood `0.0.28`, `bsqlite` requires `.Random` for SQL `random()` and `randomblob()`. `pkg/rds/package.blood` declares `.Random` explicitly and propagates it to `floci_gateway` while keeping all 21 pure service packages strictly `caps: []`.
:::

## Tier 3 — Native Binaries (`2` packages)

| Package | LOC | `caps` | Entrypoint | Responsibility |
| --- | ---: | --- | --- | --- |
| `floci_gateway` | 15,977 | `[.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]` | `floci_gateway.main` → `blood-floci` | HTTP/1.1 + TLS 1.3 server (`http.WorkerPool`), hub orchestrator across all 25 packages, cross-service integrations, multi-port PG v3/TCP/TLS relay (`:7000–7099`), MQTT 3.1.1/5.0 broker (`:1883`), container lifecycle manager, IAM enforcement, control plane (`/_floci/*`, `/_localstack/*`) |
| `floci_bench` | 2,884 | `[.Clock, .Env, .Fs, .Net, .Process, .Scheduler, .Stdio]` | `floci_bench.main` → `floci-bench` | Standalone benchmark runner (keep-alive HTTP/1.1 + SigV4 + MQTT 3.1.1 workloads, cold-start timing, `/proc/<pid>/status` RSS/VmHWM) |

## Bandage Boundary Rules

`bandage.toml` enforces hub-and-spoke isolation with `0` baseline suppressions:

- **No peer-to-peer service imports:** Pure service packages cannot import one another; every cross-service workflow (e.g., S3 → Lambda, CloudFormation → RDS, SSM → Secrets Manager) routes exclusively through `floci_gateway`.
- **Pinned infrastructure deps (`only_from`):**
  - `http` and `tls` → `floci_gateway` only
  - `kv` → `floci_storage` and `floci_gateway`
  - `zip` → `floci_lambda` only
  - `bsqlite` → `floci_rds` only
  - `floci_docker` → `floci_lambda`, `floci_rds`, and `floci_gateway`
  - `floci_bench` → `floci_core` only (isolated from every service and transport package)
