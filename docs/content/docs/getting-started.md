---
title: Getting Started
description: Install blood-floci, launch the local AWS emulator, and run your first AWS CLI and PostgreSQL/PostGIS commands.
icon: rocket
---

Prebuilt binaries ship for `linux-x86_64`, `linux-arm64`, and `macos-arm64` (~11.8 MiB tarball) with `SHA256SUMS.txt` and Sigstore build provenance attestations.

## Install

:::steps
### Install blood-floci

Install globally via [mise](https://mise.jdx.dev) (recommended):

```sh
mise use -g github:adonm/blood-floci
```

Or pin in your project's `mise.toml`:

```toml
[tools]
"github:adonm/blood-floci" = "0.3.2"
```

Alternatively, install via the SHA-256 verified POSIX installer:

```sh
curl -fsSL https://github.com/adonm/blood-floci/releases/latest/download/install.sh | sh
```

Pass `BLOOD_FLOCI_VERSION=v0.3.2` to pin a release, `--alias-floci` to also create a `floci-aws` drop-in symlink, or `uninstall` to remove.

### Start the emulator

Start `blood-floci` with all 152 AWS services enabled on `:4566` (HTTP) and `:1883` (MQTT):

```sh
blood-floci
```

For crash-safe LSM WAL persistence, native TLS 1.3, and IAM policy enforcement:

```sh
blood-floci --storage persistent --data-dir ./floci-data --tls --iam-enforcement
```

### Configure AWS CLI & run commands

In another shell, export the local AWS environment variables and run any AWS CLI, SDK, Terraform, or CDK command:

```sh
eval "$(blood-floci env)"

aws s3 mb s3://demo-bucket
aws sqs create-queue --queue-name demo-queue
aws dynamodb create-table \
  --table-name items \
  --attribute-definitions AttributeName=pk,AttributeType=S \
  --key-schema AttributeName=pk,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST
```
:::

## Container Usage (Drop-In for Floci / LocalStack)

Swap the image in `compose.yaml` — ports, `FLOCI_*` and LocalStack env vars, and `/_floci/*` / `/_localstack/*` endpoints all match:

```yaml
services:
  floci:
    image: ghcr.io/adonm/blood-floci:latest # or :minimal (~52 MiB, no Python)
    ports:
      - "4566:4566"           # AWS HTTP / TLS 1.3
      - "1883:1883"           # IoT MQTT 3.1.1 / 5.0
      - "7000-7010:7000-7010" # Optional RDS / Aurora PostgreSQL v3 TLS 1.3 listeners
```

## Quick RDS PostgreSQL & PostGIS Example

Every PostgreSQL RDS instance or Aurora cluster binds a live TCP + TLS 1.3 PostgreSQL v3 wire listener (`:7000–7099`). By default it runs on embedded pure-Blood `bsqlite`; enable `--rds-backend docker` (or `auto`) for real PostgreSQL and PostGIS containers:

```sh
# Start with real PostGIS via local Docker or rootless Podman:
blood-floci --rds-backend docker --rds-postgres-image postgis/postgis:17-3.5

# Create an RDS PostgreSQL instance and connect over TLS 1.3 (verify-full):
eval "$(blood-floci env)"
curl -fsS http://localhost:4566/_floci/ca.pem -o /tmp/floci-ca.pem
aws rds create-db-instance \
  --db-instance-identifier geodb \
  --db-instance-class db.t4g.medium \
  --engine postgres \
  --master-username geo \
  --master-user-password 'GeoPass123!' \
  --db-name geodb \
  --enable-iam-database-authentication

PGPASSWORD='GeoPass123!' psql \
  "host=localhost port=7000 user=geo dbname=geodb sslmode=verify-full sslrootcert=/tmp/floci-ca.pem" \
  -c "CREATE EXTENSION IF NOT EXISTS postgis; SELECT PostGIS_Version();"
```

:::tip[Next steps]
See the [Configuration & CLI Guide](./guides/configuration.md) for all flags and environment variables, the [Container Backends Guide](./guides/container-backends.md) for multi-service Docker/Podman orchestration, or the [Development Guide](./guides/development.md) to build from source on Blood `0.0.28`.
:::
