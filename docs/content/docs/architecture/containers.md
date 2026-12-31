---
title: Dual-Backend Containers
description: Pure-Blood Docker and rootless Podman Engine API client, reachability, warm Lambda RIE pool, and deterministic lifecycle management.
icon: cpu
---

`blood-floci` defaults to a zero-dependency native execution model (`--docker-backends native`), but can seamlessly delegate stateful or compute-heavy services to real containers via local Docker or rootless Podman without shelling out to the `docker` CLI.

## Pure-Blood Docker & Podman Engine Client (`pkg/docker`)

`pkg/docker` (`caps: [.Net, .Clock]`, `1,766` LOC) speaks the Docker/Podman HTTP/1.1 Engine API directly over `AF_UNIX` sockets and TCP:

- **Automatic socket discovery:** Checks `--docker-socket` / `FLOCI_DOCKER_SOCKET` / `DOCKER_HOST`, then auto-detects rootless Podman (`$XDG_RUNTIME_DIR/podman/podman.sock`) and Docker (`/var/run/docker.sock`).
- **Full container lifecycle:** Short-name image qualification and auto-pull, container creation with port bindings and `ExtraHosts`, start/stop/remove, `inspect`, `exec`, `restart`, `logs`, and TCP/HTTP readiness probes.
- **Bandage isolation:** `bandage.toml` restricts `floci_docker` imports strictly to `floci_lambda`, `floci_rds`, and `floci_gateway`.

## Container-to-Host Reachability & TLS

Managed containers frequently need to call back into `blood-floci` (for example, a Lambda function writing to S3, or CodeBuild/Athena staging artifacts):

- **Host alias resolution:** Automatically injects `host.containers.internal` (Podman) or `host.docker.internal` (Docker) via `ExtraHosts`, overridable with `--docker-host-alias`.
- **Multi-SAN local CA:** When `--tls` is enabled, `blood-floci` exports its local P-256 CA bundle and mounts it read-only at `/etc/floci/ca.pem` inside managed containers while serving leaf certificates valid for `localhost`, `host.docker.internal`, and `host.containers.internal`.
- **Lock-free callbacks:** `http.WorkerPool` offloads blocking Lambda invokes off the ingress reactor and releases the gateway mutex during container execution so container-to-host AWS SDK calls never deadlock.

## Dual-Backend RDS & PostgreSQL Proxy

![Pure-Blood PostgreSQL v3 TLS 1.3 and Dual-Backend RDS Pipeline](/blood-floci/assets/rds-pg-architecture.svg)

In `--rds-backend docker` (or `auto`) mode:

- **PostgreSQL / Aurora PostgreSQL:** Spawns real PostgreSQL (default `postgres:17`) or PostGIS (`postgis/postgis:17-3.5`) containers. `pg_server.blood` acts as an auth-intercepting TLS 1.3 proxy, authenticating upstream with pure-Blood RFC 7677 SCRAM-SHA-256 (`pkg/rds/pg_client.blood`) and supporting `rds.force_ssl`, SigV4 `rds-db` IAM auth, `rds_iam` PAM role handover, declarative partitioning, logical replication (`wal_level` toggle + container restart), real `pg_dump` snapshots, and ACID RDS Data API transactions.
- **MySQL, MariaDB, DocumentDB, & Neptune:** Spawns engine containers and attaches `.RawTcp` or `.TlsTcp` relay listeners on the allocated RDS port (`:7000–7099`).

## Warm Lambda RIE Pool & Multi-Service Orchestration

- **Lambda (`pkg/lambda/docker_runtime.blood`):** Supports both ZIP and `PackageType=Image` container functions with an LRU-evicted warm RIE container pool (`--lambda-warm-pool`) and a pure-Blood Lambda Runtime Interface API.
- **Gateway Container Manager (`pkg/gateway/docker_containers.blood`, `docker_compute.blood`):** Manages container-backed ElastiCache/MemoryDB (Redis/Valkey), ECR registry v2 proxy, OpenSearch cluster proxy, MSK (Kafka), MQ (ActiveMQ/RabbitMQ), ECS tasks, Batch jobs, CodeBuild projects (with `/aws/codebuild/<project>` CloudWatch Logs), and Athena (DuckDB SQL over staged S3 objects).

## Orphan Reconciliation & Deterministic Teardown

- **Label-based tracking:** Every container spawned by `blood-floci` carries ownership labels tied to the emulator instance ID.
- **Startup reconciliation:** On boot, `blood-floci` removes stale containers left behind by crashed prior runs (disable with `--no-docker-reconcile`).
- **Clean shutdown & reset:** `SIGTERM`/`SIGINT` and `POST /_floci/state/reset` deterministically stop and remove all managed containers, and `GET /_floci/containers` reports live container status, ports, and images.

See the [Container Backends Guide](../guides/container-backends.md) for flags, image overrides, and examples.
