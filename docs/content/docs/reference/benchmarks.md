---
title: Benchmarks
description: Head-to-head performance benchmarks against upstream Floci and pure-Blood -O3 microbenchmarks.
icon: history
---

![blood-floci v0.2.0 vs Upstream Floci v2.7.0 Benchmarks](/blood-floci/assets/benchmarks.svg)

Head-to-head measurements captured on the same Linux `x86_64` host (`--ops 400 --concurrency 4 --cold-runs 5`, in-memory storage) against the official upstream Quarkus GraalVM native binary (`floci-aws-linux-amd64` `v2.7.0`) using the standalone pure-Blood `floci-bench` runner (`pkg/bench`).

## Head-to-Head vs Upstream Floci

| Metric | `blood-floci` v0.2.0 | Upstream Floci v2.7.0 | Delta |
| --- | ---: | ---: | ---: |
| Binary size | **25.51 MiB** | 393.63 MiB | **15.4× smaller** |
| Cold start (median of 5) | **15.33 ms** | 77.26 ms | **5.0× faster** |
| Idle RSS | **32.75 MiB** | 196.62 MiB | **6.0× less RAM** |
| Peak RSS (VmHWM under load) | **40.25 MiB** | 261.68 MiB | **6.5× less RAM** |
| DynamoDB `PutItem` (4t) | **2,211.6 ops/s** (p50 1.71 ms) | 2,002.3 ops/s (p50 1.78 ms) | **+10.5%** |
| DynamoDB `GetItem` (4t) | **2,190.8 ops/s** (p50 1.76 ms) | 2,130.1 ops/s (p50 1.81 ms) | **+2.8%** |
| S3 `GetObject` 1 KiB (4t) | **1,765.9 ops/s** (p50 1.86 ms) | 1,653.5 ops/s (p50 2.15 ms) | **+6.8%** |
| S3 `PutObject` 1 KiB (4t) | **1,602.1 ops/s** (p50 2.46 ms) | 1,427.9 ops/s (p50 2.57 ms) | **+12.2%** |
| SQS `Send+Receive` (4t) | **1,182.3 ops/s** (p50 3.21 ms) | 1,082.1 ops/s (p50 3.60 ms) | **+9.3%** |
| MQTT 3.1.1 Pub/Sub RTT | **44,077.3 msg/s** (p50 **22 µs**, p99 **33 µs**) | — | native broker |

## Core Blood `-O3` Microbenchmarks

`20` microbenchmarks run across `7` packages (`core`, `storage`, `s3`, `sqs`, `dynamodb`, `iam`, `platform`). Representative core medians:

| Core Microbenchmark (`blood bench -O3`) | Median | p95 | Peak RSS |
| --- | ---: | ---: | ---: |
| `floci_platform.bench_mqtt_topic_match` | **61.96 ns/iter** | 62.64 ns/iter | 2.1 MiB |
| `floci_platform.bench_mqtt_encode_publish` | **70.06 ns/iter** | 76.90 ns/iter | 2.1 MiB |
| `floci_core.bench_parse_sigv4_header` | **225.6 ns/iter** | 227.0 ns/iter | 2.1 MiB |
| `floci_core.bench_claim_protocol_dynamodb` | **375.2 ns/iter** | 378.2 ns/iter | 2.2 MiB |
| `floci_core.bench_json_cbor_roundtrip` | **448.1 ns/iter** | 449.1 ns/iter | 2.1 MiB |

## Reproducing Benchmarks Locally

```sh
# Build and run the pure-Blood floci-bench runner:
mise run bench

# Compare directly against an upstream Floci binary:
./build/floci-bench --blood-bin build/blood-floci --floci-bin /path/to/floci-aws

# Run all 20 Blood -O3 microbenchmarks:
mise run bench-micro
```
