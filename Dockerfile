# syntax=docker/dockerfile:1
# check=skip=SecretsUsedInArgOrEnv
# Built with bpack (https://github.com/anomalyco/bpack) — no Docker daemon required:
#   blood build pkg/gateway -o build/blood-floci
#   bpack build -t blood-floci:local .
#   bpack build --target minimal -t blood-floci:minimal -o type=oci,dest=build/blood-floci-minimal.tar .

FROM debian:bookworm-slim AS minimal

ENV FLOCI_HOST=0.0.0.0 \
    FLOCI_PORT=4566 \
    FLOCI_MQTT_PORT=1883 \
    FLOCI_STORAGE_MODE=memory \
    FLOCI_STORAGE_PERSISTENT_PATH=/app/data \
    AWS_DEFAULT_REGION=us-east-1 \
    AWS_ACCESS_KEY_ID=test \
    AWS_SECRET_ACCESS_KEY=test

WORKDIR /app
RUN mkdir -p /app/data
COPY build/blood-floci /usr/local/bin/blood-floci

VOLUME ["/app/data"]
EXPOSE 4566 1883

ENTRYPOINT ["/usr/local/bin/blood-floci"]

FROM python:3.12-slim-bookworm AS runtime

ENV FLOCI_HOST=0.0.0.0 \
    FLOCI_PORT=4566 \
    FLOCI_MQTT_PORT=1883 \
    FLOCI_STORAGE_MODE=memory \
    FLOCI_STORAGE_PERSISTENT_PATH=/app/data \
    AWS_DEFAULT_REGION=us-east-1 \
    AWS_ACCESS_KEY_ID=test \
    AWS_SECRET_ACCESS_KEY=test

WORKDIR /app
RUN mkdir -p /app/data
COPY build/blood-floci /usr/local/bin/blood-floci

VOLUME ["/app/data"]
EXPOSE 4566 1883

ENTRYPOINT ["/usr/local/bin/blood-floci"]