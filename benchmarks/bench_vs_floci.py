#!/usr/bin/env python3
"""Head-to-head benchmark: pure-Blood blood-floci vs. upstream Quarkus Floci native binary.

Measures:
  - Binary size (MiB)
  - Cold-start latency to /_floci/health HTTP 200 (median of 5 starts)
  - Idle RSS and post-load Peak RSS (VmRSS / VmHWM from /proc/<pid>/status)
  - S3 PutObject / GetObject (1 KiB & 64 KiB) throughput & p50/p95/p99 latency
  - DynamoDB PutItem / GetItem throughput & p50/p95/p99 latency
  - SQS SendMessage / ReceiveMessage throughput & p50/p95/p99 latency
  - MQTT 3.1.1 Publish/Subscribe round-trip latency & throughput (blood-floci native broker)
"""

import argparse
import concurrent.futures
import json
import os
import signal
import socket
import statistics
import struct
import subprocess
import sys
import time
import urllib.request
import boto3
from botocore.config import Config


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def read_proc_rss_kb(pid: int) -> tuple[int, int]:
    rss = hwm = 0
    try:
        with open(f"/proc/{pid}/status", "r") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    rss = int(line.split()[1])
                elif line.startswith("VmHWM:"):
                    hwm = int(line.split()[1])
    except OSError:
        pass
    return rss, hwm


def wait_health(port: int, timeout_s: float = 15.0) -> float:
    t0 = time.perf_counter()
    deadline = t0 + timeout_s
    url = f"http://127.0.0.1:{port}/_floci/health"
    while time.perf_counter() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.5) as r:
                if r.status == 200:
                    return (time.perf_counter() - t0) * 1000.0
        except Exception:
            time.sleep(0.002)
    raise RuntimeError(f"server on port {port} did not become healthy within {timeout_s}s")


def start_server(kind: str, binary: str, port: int, mqtt_port: int = 0) -> subprocess.Popen:
    env = os.environ.copy()
    if kind == "blood-floci":
        cmd = [
            binary,
            "--host", "127.0.0.1",
            "--port", str(port),
            "--mqtt-port", str(mqtt_port),
            "--storage", "memory",
        ]
    else:
        env["QUARKUS_HTTP_HOST"] = "127.0.0.1"
        env["QUARKUS_HTTP_PORT"] = str(port)
        env["FLOCI_STORAGE_MODE"] = "memory"
        env["FLOCI_SERVICES_IOT_MQTT_ENABLED"] = "false"
        env["QUARKUS_LOG_LEVEL"] = "ERROR"
        cmd = [binary]
    return subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def stop_server(proc: subprocess.Popen) -> None:
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=3)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            proc.wait(timeout=2)
        except Exception:
            pass


def summarize_latencies(lat_ms: list[float], elapsed_s: float) -> dict:
    s = sorted(lat_ms)
    n = len(s)
    return {
        "ops": n,
        "ops_per_sec": round(n / elapsed_s, 1) if elapsed_s > 0 else 0.0,
        "p50_ms": round(s[int(0.50 * (n - 1))], 3),
        "p95_ms": round(s[int(0.95 * (n - 1))], 3),
        "p99_ms": round(s[int(0.99 * (n - 1))], 3),
        "mean_ms": round(statistics.mean(s), 3),
    }


def run_workloads(port: int, n_ops: int, concurrency: int) -> dict:
    endpoint = f"http://127.0.0.1:{port}"
    bcfg = Config(
        max_pool_connections=max(16, concurrency * 2),
        retries={"max_attempts": 1},
    )
    common = dict(
        endpoint_url=endpoint,
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=bcfg,
    )
    s3 = boto3.client("s3", **common)
    ddb = boto3.client("dynamodb", **common)
    sqs = boto3.client("sqs", **common)

    # Setup resources
    s3.create_bucket(Bucket="bench-bkt")
    ddb.create_table(
        TableName="bench-tbl",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    qurl = sqs.create_queue(QueueName="bench-q")["QueueUrl"]

    payload_1k = b"x" * 1024
    payload_64k = b"y" * (64 * 1024)

    # Warmup
    for i in range(10):
        s3.put_object(Bucket="bench-bkt", Key=f"warm-{i}", Body=payload_1k)
        s3.get_object(Bucket="bench-bkt", Key=f"warm-{i}")["Body"].read()
        ddb.put_item(TableName="bench-tbl", Item={"pk": {"S": f"w{i}"}, "v": {"S": "hello"}})
        ddb.get_item(TableName="bench-tbl", Key={"pk": {"S": f"w{i}"}})
        sqs.send_message(QueueUrl=qurl, MessageBody="warm")
        r = sqs.receive_message(QueueUrl=qurl, MaxNumberOfMessages=1)
        for m in r.get("Messages", []):
            sqs.delete_message(QueueUrl=qurl, ReceiptHandle=m["ReceiptHandle"])

    results = {}

    def bench_parallel(fn, total):
        lats = []
        t0 = time.perf_counter()
        if concurrency <= 1:
            for i in range(total):
                ts = time.perf_counter()
                fn(i)
                lats.append((time.perf_counter() - ts) * 1000.0)
        else:
            def worker(i):
                ts = time.perf_counter()
                fn(i)
                return (time.perf_counter() - ts) * 1000.0
            with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
                lats = list(ex.map(worker, range(total)))
        elapsed = time.perf_counter() - t0
        return summarize_latencies(lats, elapsed)

    results["s3_put_1k"] = bench_parallel(
        lambda i: s3.put_object(Bucket="bench-bkt", Key=f"k1-{i}", Body=payload_1k),
        n_ops,
    )
    results["s3_get_1k"] = bench_parallel(
        lambda i: s3.get_object(Bucket="bench-bkt", Key=f"k1-{i}")["Body"].read(),
        n_ops,
    )
    n_64k = max(50, n_ops // 4)
    results["s3_put_64k"] = bench_parallel(
        lambda i: s3.put_object(Bucket="bench-bkt", Key=f"k64-{i}", Body=payload_64k),
        n_64k,
    )
    results["s3_get_64k"] = bench_parallel(
        lambda i: s3.get_object(Bucket="bench-bkt", Key=f"k64-{i}")["Body"].read(),
        n_64k,
    )
    results["ddb_put_item"] = bench_parallel(
        lambda i: ddb.put_item(
            TableName="bench-tbl",
            Item={"pk": {"S": f"item-{i}"}, "num": {"N": str(i)}, "payload": {"S": "bench-value"}},
        ),
        n_ops,
    )
    results["ddb_get_item"] = bench_parallel(
        lambda i: ddb.get_item(TableName="bench-tbl", Key={"pk": {"S": f"item-{i}"}}),
        n_ops,
    )
    results["sqs_send_recv"] = bench_parallel(
        lambda i: (
            sqs.send_message(QueueUrl=qurl, MessageBody=f"msg-{i}"),
            sqs.receive_message(QueueUrl=qurl, MaxNumberOfMessages=1),
        ),
        n_ops,
    )
    return results


def bench_mqtt(mqtt_port: int, n_msgs: int) -> dict:
    def utf8(v: str) -> bytes:
        b = v.encode()
        return struct.pack("!H", len(b)) + b

    def remlen(n: int) -> bytes:
        out = bytearray()
        while True:
            b = n % 128
            n //= 128
            if n:
                b |= 0x80
            out.append(b)
            if not n:
                break
        return bytes(out)

    def read_exact(sock, n):
        buf = bytearray()
        while len(buf) < n:
            ch = sock.recv(n - len(buf))
            if not ch:
                raise EOFError("eof")
            buf.extend(ch)
        return bytes(buf)

    def read_pkt(sock):
        hdr = read_exact(sock, 1)
        mult, val, raw = 1, 0, bytearray()
        while True:
            b = read_exact(sock, 1)[0]
            raw.append(b)
            val += (b & 0x7F) * mult
            if not (b & 0x80):
                break
            mult *= 128
        return hdr + bytes(raw) + (read_exact(sock, val) if val else b"")

    def conn(cid):
        c = socket.create_connection(("127.0.0.1", mqtt_port), timeout=5)
        c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        body = utf8("MQTT") + bytes([4, 2, 0, 60]) + utf8(cid)
        c.sendall(bytes([0x10]) + remlen(len(body)) + body)
        assert read_pkt(c) == b"\x20\x02\x00\x00"
        return c

    sub = conn("bench-sub")
    pub = conn("bench-pub")
    try:
        sb = b"\x00\x01" + utf8("bench/topic") + b"\x00"
        sub.sendall(bytes([0x82]) + remlen(len(sb)) + sb)
        assert read_pkt(sub) == b"\x90\x03\x00\x01\x00"
        pb = utf8("bench/topic") + (b"m" * 64)
        pkt = bytes([0x30]) + remlen(len(pb)) + pb
        lats = []
        t0 = time.perf_counter()
        for _ in range(n_msgs):
            ts = time.perf_counter()
            pub.sendall(pkt)
            read_pkt(sub)
            lats.append((time.perf_counter() - ts) * 1000.0)
        elapsed = time.perf_counter() - t0
        return summarize_latencies(lats, elapsed)
    finally:
        sub.close()
        pub.close()


def benchmark_target(kind: str, binary: str, n_ops: int, concurrency: int, cold_runs: int) -> dict:
    size_mib = round(os.path.getsize(binary) / (1024 * 1024), 2)
    cold_starts = []
    for _ in range(cold_runs):
        port = free_port()
        p = start_server(kind, binary, port, mqtt_port=0)
        try:
            cold_starts.append(round(wait_health(port), 2))
        finally:
            stop_server(p)

    port = free_port()
    mqtt_port = free_port() if kind == "blood-floci" else 0
    p = start_server(kind, binary, port, mqtt_port=mqtt_port)
    try:
        wait_health(port)
        time.sleep(0.2)
        idle_rss_kb, _ = read_proc_rss_kb(p.pid)
        workloads = run_workloads(port, n_ops=n_ops, concurrency=concurrency)
        if kind == "blood-floci":
            workloads["mqtt_pubsub_rtt"] = bench_mqtt(mqtt_port, n_msgs=min(n_ops, 500))
        load_rss_kb, peak_hwm_kb = read_proc_rss_kb(p.pid)
    finally:
        stop_server(p)

    return {
        "kind": kind,
        "binary": binary,
        "binary_size_mib": size_mib,
        "cold_start_ms_samples": cold_starts,
        "cold_start_ms_median": round(statistics.median(cold_starts), 2),
        "idle_rss_mib": round(idle_rss_kb / 1024.0, 2),
        "load_rss_mib": round(load_rss_kb / 1024.0, 2),
        "peak_hwm_mib": round(peak_hwm_kb / 1024.0, 2),
        "workloads": workloads,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blood-bin", default="build/blood-floci")
    ap.add_argument("--floci-bin", default="", help="Optional path to upstream floci-aws native binary for head-to-head comparison")
    ap.add_argument("--ops", type=int, default=400)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--cold-runs", type=int, default=5)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    report = {
        "params": {"ops": args.ops, "concurrency": args.concurrency, "cold_runs": args.cold_runs},
        "blood_floci": benchmark_target("blood-floci", args.blood_bin, args.ops, args.concurrency, args.cold_runs),
    }
    if args.floci_bin and os.path.exists(args.floci_bin):
        report["upstream_floci"] = benchmark_target("upstream-floci", args.floci_bin, args.ops, args.concurrency, args.cold_runs)

    out_json = json.dumps(report, indent=2)
    if args.out:
        with open(args.out, "w") as f:
            f.write(out_json + "\n")
    print(out_json)


if __name__ == "__main__":
    main()