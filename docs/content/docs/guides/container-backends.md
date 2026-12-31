---
title: Container Backends
description: Run real Docker or rootless Podman containers for RDS/PostGIS, Lambda RIE, ElastiCache, ECR, OpenSearch, MSK, MQ, ECS, Batch, CodeBuild, and Athena.
icon: cpu
---

By default, `blood-floci` runs in `--docker-backends native` mode with zero external daemon dependencies. When you need real database extensions (such as PostGIS), container-image Lambdas, or real broker/search engines, opt in globally or per service.

## Enabling Container Backends

- **Global umbrella flag:** `--docker-backends auto` (use Docker/Podman if reachable, otherwise fall back to native) or `--docker-backends docker` (require container runtime).
- **Per-service override:** `--rds-backend`, `--lambda-executor`, `--elasticache-backend`, `--ecr-backend`, `--opensearch-backend`, `--msk-backend`, `--mq-backend`, `--ecs-backend`, `--batch-backend`, `--codebuild-backend`, and `--athena-backend`.

```sh
# Auto-detect Docker or rootless Podman across all supported container services:
blood-floci --docker-backends auto

# Or enable only RDS PostgreSQL/PostGIS and Docker Lambda:
blood-floci --rds-backend docker --rds-postgres-image postgis/postgis:17-3.5 --lambda-executor docker
```

## Socket Discovery & Rootless Podman

`pkg/docker` connects directly over `AF_UNIX` or TCP without invoking any external `docker` or `podman` binary:

1. `--docker-socket` / `FLOCI_DOCKER_SOCKET` / `DOCKER_HOST` (supports `unix://...` or `tcp://host:port`)
2. Rootless Podman: `$XDG_RUNTIME_DIR/podman/podman.sock`
3. System Docker: `/var/run/docker.sock`

:::tip[Enabling the rootless Podman socket]
On Linux with rootless Podman, ensure the user socket is active:
`systemctl --user enable --now podman.socket`
:::

## Supported Container-Backed Services

| Service | Flag | Engine / Runtime |
| --- | --- | --- |
| **RDS / Aurora PostgreSQL** | `--rds-backend` | `postgres:17` or `postgis/postgis:17-3.5` behind pure-Blood TLS 1.3 + SCRAM-SHA-256 auth-intercepting proxy |
| **RDS MySQL & MariaDB** | `--rds-backend` | `--rds-mysql-image` / `--rds-mariadb-image` over `.RawTcp` relay |
| **DocumentDB & Neptune** | `--rds-backend` | `--docdb-image` (MongoDB) / `--neptune-image` (Gremlin) over `.TlsTcp` / `.RawTcp` relay |
| **Lambda** | `--lambda-executor` | Warm RIE container pool (`--lambda-warm-pool`) for ZIP and `PackageType=Image` functions + lock-free callbacks |
| **ElastiCache / MemoryDB** | `--elasticache-backend` | Redis / Valkey containers with host port mapping |
| **ECR** | `--ecr-backend` | Registry v2 proxy (`/v2/*`) backed by a local OCI registry container |
| **OpenSearch** | `--opensearch-backend` | OpenSearch container proxied by virtual host (`<domain>.<region>.opensearch.localhost:4566`) |
| **MSK** | `--msk-backend` | Kafka broker container with advertised listener configuration |
| **Amazon MQ** | `--mq-backend` | ActiveMQ / RabbitMQ broker containers |
| **ECS & AWS Batch** | `--ecs-backend`, `--batch-backend` | Live task/job container execution with exit-code and log capture |
| **CodeBuild** | `--codebuild-backend` | Build container execution with source staging and `/aws/codebuild/<project>` CloudWatch Logs |
| **Athena** | `--athena-backend` | DuckDB SQL execution (`datacatering/duckdb`) over staged S3 buckets with CSV results written back to S3 |

## Diagnostics & Cleanup

- Inspect running managed containers at any time:

```sh
curl -fsS http://localhost:4566/_floci/containers
```

- Reset all emulator state and tear down all managed containers:

```sh
curl -fsS -X POST http://localhost:4566/_floci/state/reset
```

- On startup, `blood-floci` cleans up orphan containers left by previous crashed instances. Pass `--no-docker-reconcile` (or `FLOCI_DOCKER_RECONCILE=false`) to disable orphan cleanup.
