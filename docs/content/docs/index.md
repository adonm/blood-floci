---
title: blood-floci
description: Pure-Blood, capability-isolated local AWS cloud emulator modeled on Floci.
icon: book
---

`blood-floci` is a **100% pure-[Blood](https://github.com/anomalyco/blood) (`0.0.28`)** drop-in local AWS cloud emulator modeled on [Floci](https://github.com/floci-io/floci) (`215.6k` LOC across `330` `.blood` files and `28` workspace packages) with **zero `unsafe`**, **zero `extern`/FFI**, and **zero Bandage baseline suppressions**.

It ships as a single native binary (~**15 ms** cold start, **40 MiB** peak RAM) covering **153 AWS services** (`10,241` operations), an embedded **MQTT 3.1.1 / 5.0** broker, live **PostgreSQL v3 TLS 1.3** listeners, **S3 Tables / Apache Iceberg REST**, and opt-in **Docker / Podman container backends** across Lambda, RDS/Aurora/DocumentDB/Neptune, ElastiCache, ECR, OpenSearch, MSK, MQ, ECS, Batch, CodeBuild, and Athena.

![blood-floci Capability-Isolated Architecture](/blood-floci/assets/architecture.svg)

## Key Properties

- **Zero `unsafe` and zero C/FFI:** HTTP/1.1, TLS 1.3 (`tls.Unaudited`), PostgreSQL v3 wire/SCRAM-SHA-256, MQTT 3.1.1/5.0, Docker Engine `AF_UNIX`/TCP, LSM WAL storage (`kv`), embedded SQL (`bsqlite`), XML/JSON/CBOR/YAML/ZIP codecs, and symmetric/asymmetric crypto are all written in safe Blood.
- **Compile-time capability isolation:** `22` AWS service & primitive packages declare `caps: []` and run on Blood's deterministic VM test lane (`334` VM tests + `23` VM fuzz roots), while `6` native packages isolate host I/O behind explicit manifests enforced by `bandage.toml`.
- **Drop-in for Floci and LocalStack:** Matches ports (`:4566` HTTP/TLS, `:1883` MQTT, `:7000–7099` RDS), `FLOCI_*` and LocalStack environment variables, `/_floci/*` and `/_localstack/*` control-plane endpoints, and the `floci-aws` CLI alias.
- **Zero-dependency default, opt-in real containers:** Starts standalone in ~15 ms with embedded `bsqlite` RDS and native process Lambda; flip `--docker-backends docker` or `auto` to delegate to Docker or rootless Podman for PostGIS, Lambda RIE images, Redis/Valkey, OpenSearch, Kafka, ActiveMQ, ECS, Batch, CodeBuild, and Athena DuckDB.

:::warning[Unaudited crypto & TLS]
Blood `0.0.28` cryptographic and TLS packages (`std.crypto`, `pkg/tls` via `tls.Unaudited`) are pre-alpha and unaudited. Use `blood-floci` strictly for local development, CI, and integration testing — never in production.
:::

## Explore the Docs

:::cards
::card[Getting Started](./getting-started.md){icon=rocket}
Install blood-floci via mise, curl, or GHCR container and run your first AWS CLI commands.
::card[Architecture Overview](./architecture/index.md){icon=layers}
Core Blood-native principles, hub-and-spoke dispatch, persistence model, and known constraints.
::card[Package Graph & Capabilities](./architecture/packages.md){icon=folder}
All 28 workspace packages, manifest capability ceilings, and Bandage isolation boundaries.
::card[Protocols & Listeners](./architecture/protocols.md){icon=globe}
6-protocol AWS classifier, HTTP/1.1 + TLS 1.3 worker pool, PG v3 relay, and embedded MQTT broker.
::card[Configuration & CLI](./guides/configuration.md){icon=terminal}
CLI flags, FLOCI_* and LocalStack environment precedence, and control-plane endpoints.
::card[Container Backends](./guides/container-backends.md){icon=cpu}
Enable Docker or rootless Podman backends for PostGIS, Lambda RIE, ECR, OpenSearch, and more.
::card[Verification & Quality](./guides/verification.md){icon=shield}
457 workspace tests, 28/28 pkg/verify suites & 5 refinement proofs, VM fuzzing, sanitizers, and Bandage gates.
::card[Roadmap](./reference/roadmap.md){icon=list}
Completed v0.1.0–v0.3.2 releases and upcoming Waves 1–4 toward v1.0.0.
:::
