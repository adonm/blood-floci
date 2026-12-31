---
title: Benchmarks
description: Head-to-head performance benchmarks against upstream Floci and pure-Blood -O3 microbenchmarks.
icon: history
---

![blood-floci v0.4.0 vs Upstream Floci v2.7.0 Benchmarks](/blood-floci/assets/benchmarks.svg)

Head-to-head measurements captured on the same Linux `x86_64` host (`--ops 400 --concurrency 4 --cold-runs 5`, in-memory storage, persistent HTTP/1.1 keep-alive connections) against the official upstream Quarkus GraalVM native binary (`floci-aws-linux-amd64` `v2.7.0`) using the standalone pure-Blood `floci-bench` runner (`pkg/bench`).

## Head-to-Head vs Upstream Floci

| Metric | `blood-floci` v0.4.0 | Upstream Floci v2.7.0 | Delta |
| --- | ---: | ---: | ---: |
| Binary size | **24.89 MiB** | 393.63 MiB | **15.8× smaller** |
| Cold start (median of 5) | **26.09 ms** | 100.20 ms | **3.8× faster** |
| Idle RSS | **34.74 MiB** | 196.73 MiB | **5.7× less RAM** |
| Peak RSS (VmHWM under load) | **57.06 MiB** | 282.20 MiB | **4.9× less RAM** |
| S3 `GetObject` 1 KiB (4t) | **44,400.4 ops/s** (p50 0.083 ms) | 13,028.7 ops/s (p50 0.261 ms) | **3.4× faster (+240.8%)** |
| S3 `PutObject` 1 KiB (4t) | **32,024.8 ops/s** (p50 0.108 ms) | 5,348.5 ops/s (p50 0.355 ms) | **6.0× faster (+498.8%)** |
| S3 `GetObject` 64 KiB (4t) | **18,718.4 ops/s** (p50 0.179 ms) | 8,080.1 ops/s (p50 0.452 ms) | **2.3× faster (+131.7%)** |
| SQS `Send+Receive` (4t) | **15,236.7 ops/s** (p50 0.246 ms) | 3,693.5 ops/s (p50 1.004 ms) | **4.1× faster (+312.5%)** |
| DynamoDB `GetItem` (4t) | **8,026.3 ops/s** (p50 0.484 ms) | 6,474.6 ops/s (p50 0.382 ms) | **+24.0%** |
| DynamoDB `PutItem` (4t) | 4,656.8 ops/s (p50 0.899 ms) | **6,523.7 ops/s** (p50 0.479 ms) | -28.6% |
| S3 `PutObject` 64 KiB (4t) | 1,013.5 ops/s (p50 3.924 ms) | **5,242.9 ops/s** (p50 0.700 ms) | -80.7% (pure-Blood MD5+SHA256+CRC32) |
| MQTT 3.1.1 Pub/Sub RTT | **40,803.0 msg/s** (p50 **24 µs**, p99 **51 µs**) | — | native broker |

## Core Blood `-O3` Microbenchmarks & `@derive(std.SoA)`

`38` microbenchmarks run across `13` packages (`core`, `storage`, `s3`, `sqs`, `dynamodb`, `iam`, `platform`, `cloudwatch`, `gateway`, `rds`, `apigateway`, `universal`, `bench`). Representative medians:

| Microbenchmark (`blood bench -O3`) | Median | p95 | Peak RSS |
| --- | ---: | ---: | ---: |
| `floci_storage.bench_scoped_key` | **88.19 ns/iter** | 135.5 ns/iter | 3.3 MiB |
| `floci_gateway.bench_gateway_aws_to_http_response` | **161.3 ns/iter** | 166.4 ns/iter | 3.5 MiB |
| `floci_platform.bench_mqtt_topic_match` | **195.9 ns/iter** | 423.9 ns/iter | 3.3 MiB |
| `floci_gateway.bench_gateway_resolve_iam_target_s3` | **334.9 ns/iter** | 361.2 ns/iter | 3.9 MiB |
| `floci_rds.bench_rds_sql_column_type_from_decl` | **435.6 ns/iter** | 445.4 ns/iter | 3.2 MiB |
| `floci_dynamodb.bench_dynamodb_scan_meta_soa` (AoS: 582.6 ns) | **561.7 ns/iter** | 575.3 ns/iter | 3.2 MiB |
| `floci_universal.bench_universal_cbor_roundtrip` | **634.7 ns/iter** | 691.5 ns/iter | 3.4 MiB |
| `floci_cloudwatch.bench_cloudwatch_metric_scan_soa` (AoS: 674.4 ns) | **663.5 ns/iter** | 782.5 ns/iter | 3.4 MiB |
| `floci_rds.bench_rds_parse_named_sql_params` | **2,089.1 ns/iter** | 4,244.8 ns/iter | 3.3 MiB |
| `floci_apigateway.bench_apigateway_v2_list_apis` | **11,599 ns/iter** | 21,049 ns/iter | 4.5 MiB |
| `floci_bench.bench_latency_summarize_soa` (AoS: 45,026 ns) | **43,371 ns/iter** | 46,903 ns/iter | 3.4 MiB |

## Reproducing Benchmarks & Profile Ratchets Locally

```sh
# Build and run the pure-Blood floci-bench runner:
mise run bench

# Compare directly against an upstream Floci binary:
./build/floci-bench --blood-bin build/blood-floci --floci-bin /path/to/floci-aws

# Run all 38 Blood -O3 microbenchmarks across 13 packages:
mise run bench-micro

# Run BIR proof, static codegen census, and allocation/heap-live profile ratchet:
mise run profile
mise run profile-compare
```
