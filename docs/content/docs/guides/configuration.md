---
title: Configuration & CLI
description: CLI flags, FLOCI_* and LocalStack environment variables, precedence rules, and control-plane endpoints.
icon: terminal
---

`blood-floci` resolves configuration using a strict four-level precedence chain:

**CLI flags** > **`FLOCI_*` environment variables** > **LocalStack environment variables** (`EDGE_PORT`, `DEFAULT_REGION`, `SERVICES`, `PERSISTENCE`) > **defaults**.

## Subcommands

```sh
blood-floci [OPTIONS]      # Start the emulator (HTTP/TLS, MQTT, optional RDS/container backends)
blood-floci env [OPTIONS]  # Print shell exports (AWS_ENDPOINT_URL, AWS_DEFAULT_REGION, creds)
blood-floci --version      # Print version string
blood-floci --help         # Print full CLI reference
```

## CLI Flags & Environment Variables

| Flag | Env Var | Default | Description |
| --- | --- | --- | --- |
| `-p, --port` | `FLOCI_PORT` / `EDGE_PORT` | `4566` | AWS HTTP/TLS listen port |
| `--mqtt-port` | `FLOCI_MQTT_PORT` | `1883` | IoT MQTT 3.1.1/5.0 broker port (`0` disables) |
| `--host` | `FLOCI_HOST` / `FLOCI_HOSTNAME` | `0.0.0.0` | Bind address |
| `--base-url` | `FLOCI_BASE_URL` | `http://localhost:4566` | Public endpoint URL |
| `--region` | `FLOCI_DEFAULT_REGION` | `us-east-1` | Default AWS region |
| `--account-id` | `FLOCI_DEFAULT_ACCOUNT_ID` | `000000000000` | Default 12-digit AWS account ID |
| `--storage` | `FLOCI_STORAGE_MODE` | `memory` | `memory` \| `persistent` \| `hybrid` \| `wal` |
| `--data-dir` | `FLOCI_STORAGE_PERSISTENT_PATH` | `./floci-data` | `kv.KvDb` LSM WAL directory |
| `--services` | `FLOCI_SERVICES` | all 152 | Comma-separated service allowlist |
| `--docker-backends` | `FLOCI_DOCKER_BACKENDS` | `native` | Umbrella container mode: `native` \| `docker` \| `auto` |
| `--docker-socket` | `FLOCI_DOCKER_SOCKET` / `DOCKER_HOST` | auto-detect | Docker/Podman socket path or `tcp://` URL |
| `--docker-host-alias` | `FLOCI_DOCKER_HOST_ALIAS` | auto | Override container-to-host alias (`host.containers.internal` / `host.docker.internal`) |
| `--no-docker-reconcile` | `FLOCI_DOCKER_RECONCILE=false` | `true` | Skip orphan container cleanup on startup |
| `--lambda-executor` | `FLOCI_LAMBDA_EXECUTOR` | `process` | `process` \| `docker` \| `auto` \| `mock` |
| `--lambda-warm-pool` | `FLOCI_LAMBDA_WARM_POOL` | `true` | Keep warm Lambda RIE containers alive with LRU eviction |
| `--rds-backend` | `FLOCI_RDS_BACKEND` | `bsqlite` | `bsqlite` (embedded) \| `docker` (`podman`) \| `auto` |
| `--rds-postgres-image` | `FLOCI_RDS_POSTGRES_IMAGE` | `postgres:17` | PostgreSQL image (also `--rds-mysql-image`, `--rds-mariadb-image`, `--docdb-image`, `--neptune-image`) |
| `--<svc>-backend` | `FLOCI_<SVC>_BACKEND` | inherits | Per-service override for `elasticache`, `ecr`, `opensearch`, `msk`, `mq`, `ecs`, `batch`, `codebuild`, `athena` |
| `--tls` | `FLOCI_TLS_ENABLED` | `false` | Enable HTTPS TLS 1.3 with pure-Blood local CA |
| `--iam-enforcement` | `FLOCI_IAM_ENFORCEMENT` | `false` | Enforce IAM policies (alias: `--iam-enforce`) |

## Control-Plane Endpoints

Both `/_floci/*` and LocalStack-compatible `/_localstack/*` paths are supported:

| Endpoint | Purpose |
| --- | --- |
| `GET /_floci/health` | Liveness and service readiness JSON (`{"status":"running",...}`) |
| `GET /_floci/info` | Implementation metadata (`blood-floci`), version, active ports, enabled services |
| `GET /_floci/containers` | Active managed Docker/Podman containers, ports, images, and emulator instance ID |
| `GET /_floci/ca.pem` | Download the pure-Blood local P-256 CA certificate in PEM format |
| `POST /_floci/state/reset` | Clear all in-memory state, persisted `KvDb` snapshots, and managed containers |
| `GET \| DELETE /_aws/ses` | Inspect or clear captured SES v1/v2 email messages (LocalStack-compatible) |
| `GET /_floci/ses/messages` | Inspect captured SES messages (Floci native path) |
| `GET /_floci/iam/audit` | Inspect IAM policy enforcement decisions when `--iam-enforcement` is active |

## Common Configurations

### Fast ephemeral CI run

```sh
blood-floci --host 127.0.0.1 --port 4566 --mqtt-port 0 --storage memory
```

### Persistent HTTPS with IAM enforcement

```sh
blood-floci --storage persistent --data-dir ./floci-data --tls --iam-enforcement
```

### LocalStack drop-in environment

```sh
EDGE_PORT=4566 DEFAULT_REGION=eu-west-1 SERVICES=s3,sqs,dynamodb,iam,sts blood-floci
```
