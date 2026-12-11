"""Collect versioned, route-filtered hello traces using the legacy k6 profiles."""

import base64
import csv
import gzip
import json
import math
import os
import re
import runpy
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
capacity = runpy.run_path(str(HERE / "calibrate-hello.py"))
collector = runpy.run_path(str(HERE / "collect-metrics.py"))
run, pod, KUBE = (capacity[key] for key in ("run", "pod", "KUBE"))
PROMETHEUS = "http://127.0.0.1:19090"
TARGET = "http://capacity-control-plane:30080"
FILES = {
    "constant": "constant-traffic.js",
    "ramp-up": "ramp-up.js",
    "spike": "spike-test.js",
    "periodic": "periodic-traffic.js",
}
INTERVAL = 5
DURATION = 180
CAPACITY_EVIDENCE = ROOT / "experiments/results/hello-capacity-actions-48761382759.json"


def schedule(workload, safe, duration=DURATION):
    low, middle, high = safe // 5, safe // 2, safe * 4 // 5
    scenario = dict(timeUnit="1s", preAllocatedVUs=10, maxVUs=25, gracefulStop="5s")
    if workload == "constant":
        return dict(scenario, executor="constant-arrival-rate", rate=middle, duration=f"{duration}s")
    patterns = {
        "ramp-up": [(60, middle), (60, high), (60, high)],
        "spike": [(55, low), (5, safe), (20, safe), (5, low), (95, low)],
        "periodic": [(30, high), (30, low)] * 3,
    }
    return dict(scenario, executor="ramping-arrival-rate", startRate=low,
                stages=[dict(duration=f"{seconds}s", target=rate)
                        for seconds, rate in patterns[workload]])


def offered(scenario):
    if scenario["executor"] == "constant-arrival-rate":
        return [scenario["rate"]] * (DURATION // INTERVAL)
    rates = []
    start = scenario["startRate"]
    for stage in scenario["stages"]:
        duration = int(stage["duration"].removesuffix("s"))
        end = stage["target"]
        rates.extend(start + (end - start) * (offset + INTERVAL / 2) / duration
                     for offset in range(0, duration, INTERVAL))
        start = end
    return rates


def prom(api, query, **parameters):
    return collector["prometheus_query"](api, query, base_url=PROMETHEUS, **parameters)


def series(query, start_ms):
    values = prom("query_range", query, start=(start_ms + INTERVAL * 1000) / 1000,
                  end=(start_ms + DURATION * 1000) / 1000, step=INTERVAL)
    if len(values) > 1:
        raise ValueError(f"Expected one aggregate series for {query}")
    return {round(ts * 1000): float(value) for ts, value in (values[0]["values"] if values else [])
            if math.isfinite(float(value))}


def metrics_queries(route):
    selector = f'job="order-service",uri={json.dumps(route)}'
    counter = "http_server_requests_seconds_count"
    bucket = "http_server_requests_seconds_bucket"
    return {
        "actual_rps": f"sum(rate({counter}{{{selector}}}[15s]))",
        "p95_latency_ms": f"1000 * histogram_quantile(0.95,sum by (le)(rate({bucket}{{{selector}}}[15s])))",
        "jvm_memory_mb": collector["QUERIES"]["jvm_memory_mb"],
        "process_cpu_usage": collector["QUERIES"]["process_cpu_usage"],
        "cpu_cores_used": 'sum(rate(process_cpu_time_ns_total{job="order-service"}[15s])) / 1e9',
        "total_requests": f"sum({counter}{{{selector}}})",
        "replica_count": 'sum(up{job="order-service"})',
    }


def read_events(path, summary):
    events = []
    start_ms = None
    names = {"http_reqs", "http_req_failed", "dropped_iterations"}
    tally = Counter()
    with gzip.open(path, "rt", encoding="utf-8") as source:
        for line in source:
            point = json.loads(line)
            if point["type"] != "Point":
                continue
            metric, data = point["metric"], point["data"]
            if metric == "workload_start_ms":
                if start_ms is not None:
                    raise ValueError("Multiple k6 start markers")
                start_ms = int(data["value"])
            if metric in names:
                stamp = datetime.fromisoformat(data["time"].replace("Z", "+00:00"))
                value = int(data["value"])
                events.append((round(stamp.timestamp() * 1000), metric, value))
                tally[metric] += value
    expected = {
        "http_reqs": summary["http_reqs"]["count"],
        "http_req_failed": summary["http_req_failed"]["passes"],
        "dropped_iterations": summary.get("dropped_iterations", {}).get("count", 0),
    }
    if start_ms is None or any(tally[name] != value for name, value in expected.items()):
        raise ValueError(f"Incomplete k6 event stream: {tally}, expected {expected}")
    buckets, outside = {}, Counter()
    for stamp, metric, value in events:
        slot = (stamp - start_ms) // (INTERVAL * 1000)
        if 0 <= slot < DURATION // INTERVAL:
            buckets.setdefault(slot, Counter())[metric] += value
        else:
            outside[metric] += value
    return start_ms, buckets, dict(outside)


def launch_k6(directory, filename, scenario, route, *, raw=True, pod_name=None):
    directory.mkdir()
    root = ROOT / "load-tests/k6"
    command = [
        "docker", "run", "--rm", "--name", "hello-dataset-k6", "--user", "0:0",
        "--network", "kind", "-e", f"BASE_URL={TARGET}", "-e", f"TARGET_PATH={route}",
        "-e", "NO_PROXY=capacity-control-plane", "-e", "no_proxy=capacity-control-plane",
        "-e", f"WORKLOAD_SCENARIO={json.dumps(scenario)}", "-v", f"{root}:/scripts:ro",
        "-v", f"{directory}:/results", "grafana/k6:0.57.0", "run", "--quiet",
        "--summary-export=/results/k6-summary.json",
    ]
    if raw:
        command.extend(["--out", "json=/results/k6-points.json.gz"])
    command.append(f"/scripts/{filename}")
    memory = []
    with (directory / "k6.log").open("w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 240
            while process.poll() is None:
                if time.monotonic() > deadline:
                    raise TimeoutError("k6 workload exceeded its deadline")
                try:
                    process.wait(timeout=INTERVAL)
                except subprocess.TimeoutExpired:
                    if pod_name:
                        try:
                            stamp = round(time.time() * 1000)
                            nbytes = int(run(*KUBE, "exec", pod_name, "--", "cat",
                                             "/sys/fs/cgroup/memory.current", timeout=4))
                            memory.append((stamp, nbytes))
                        except (subprocess.SubprocessError, ValueError):
                            pass  # A missed optional sample stays missing.
        finally:
            if process.poll() is None:
                subprocess.run(["docker", "rm", "-f", "hello-dataset-k6"], timeout=15, check=False)
    (directory / "k6-exit-code.txt").write_text(f"{process.returncode}\n")
    (directory / "memory-samples.json").write_text(json.dumps(memory) + "\n")
    if process.returncode:
        raise RuntimeError(f"k6 failed in {directory.name} with exit {process.returncode}")
    return json.loads((directory / "k6-summary.json").read_text())["metrics"], memory


def collect(batch, name, workload, route, safe):
    folder = batch / workload
    scenario = schedule(workload, safe)
    summary, memory = launch_k6(folder, FILES[workload], scenario, route, pod_name=name)
    time.sleep(30)  # Cooldown and final scrape; no business requests in this interval.
    start, buckets, outside = read_events(folder / "k6-points.json.gz", summary)
    queries = metrics_queries(route)
    metrics = {key: series(query, start) for key, query in queries.items()}
    rates = offered(scenario)
    if len(rates) != DURATION // INTERVAL:
        raise ValueError("Offered schedule does not match the sampling grid")
    rows = []
    for i, rate in enumerate(rates):
        end_ms = start + (i + 1) * INTERVAL * 1000
        events = buckets.get(i, {})
        row = dict(timestamp_utc=datetime.fromtimestamp(end_ms / 1000, timezone.utc).isoformat(),
                   elapsed_seconds=(i + 1) * INTERVAL, run_id=f"{batch.name}-{workload}",
                   workload=workload, target_endpoint=route, offered_rps=rate,
                   failed_requests=events.get("http_req_failed", 0),
                   dropped_iterations=events.get("dropped_iterations", 0),
                   k6_requests=events.get("http_reqs", 0))
        row.update({key: values.get(end_ms) for key, values in metrics.items()})
        nearest = min(memory, key=lambda entry: abs(entry[0] - end_ms), default=None)
        row["container_memory_mb"] = nearest[1] / 1024**2 if nearest and abs(nearest[0] - end_ms) <= 3000 else None
        rows.append(row)
    missing = {key: sum(row[key] is None for row in rows) for key in rows[0]}
    required = ("actual_rps", "p95_latency_ms", "jvm_memory_mb", "process_cpu_usage", "total_requests", "replica_count")
    totals = [row["total_requests"] for row in rows if row["total_requests"] is not None]
    valid = (
        all(missing[key] == 0 for key in required)
        and all(row["replica_count"] == 1 for row in rows)
        and totals == sorted(totals)
        and summary["checks"]["fails"] == 0
        and summary.get("dropped_iterations", {}).get("count", 0) == 0
    )
    csv_path = batch / f"{workload}-traffic.csv"
    with csv_path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    manifest = dict(
        run_id=f"{batch.name}-{workload}", workload=workload, endpoint=route,
        start_epoch_ms=start, duration_seconds=DURATION, sample_interval_seconds=INTERVAL,
        scenario=scenario, queries=queries, rows=len(rows), missing=missing, valid=valid,
        requests=summary["http_reqs"]["count"], achieved_rps=summary["http_reqs"]["rate"],
        p95_ms=summary["http_req_duration"]["p(95)"], failed_requests=summary["http_req_failed"]["passes"],
        failed_checks=summary["checks"]["fails"],
        dropped_iterations=summary.get("dropped_iterations", {}).get("count", 0),
        events_outside_sampling_grid=outside,
    )
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    export = {str(p.relative_to(batch)): p.read_text()
              for p in (csv_path, folder / "manifest.json", folder / "k6-summary.json")}
    print(f"::notice title=dataset-{workload}::" + base64.b64encode(gzip.compress(json.dumps(export).encode())).decode(),
          flush=True)
    return valid


def main(batch):
    batch.mkdir(parents=True, exist_ok=True)
    safe = json.loads(CAPACITY_EVIDENCE.read_text())["safe_rps"]
    route = "/api/hello"
    run(*KUBE, "apply", "-f", "infrastructure/kubernetes/capacity-demo.yaml")
    run(*KUBE, "rollout", "status", "deployment/order-service", "--timeout=180s", timeout=190)
    initial = pod()
    name = initial["metadata"]["name"]
    if initial["status"]["containerStatuses"][0]["restartCount"] or json.loads(run(*KUBE, "get", "hpa", "-o", "json"))["items"]:
        raise RuntimeError("Unexpected restart or autoscaler in the experiment")
    quota, period, memory = map(int, run(
        *KUBE, "exec", name, "--", "cat", "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/memory.max"
    ).split())
    if quota * 5 != period or memory != 256 * 1024**2:
        raise RuntimeError("The calibrated CPU and memory limits are not enforced")
    metadata = dict(batch=batch.name, git_sha=run("git", "rev-parse", "HEAD"), hardware=run("lscpu"),
                    image_id=initial["status"]["containerStatuses"][0]["imageID"], profile="demo",
                    cgroup_cpu_quota=quota, cgroup_cpu_period=period, cgroup_memory_bytes=memory,
                    safe_rps=safe, safe_capacity_source=CAPACITY_EVIDENCE.name, order=list(FILES),
                    replicas=1, autoscaling=False, prometheus="prom/prometheus:v3.5.0",
                    k6="grafana/k6:0.57.0", scrape_interval_seconds=5, warmup_seconds=45,
                    cooldown_seconds=30, workflow_run_id=os.environ.get("GITHUB_RUN_ID"))
    (batch / "configuration.json").write_text(json.dumps(metadata, indent=2) + "\n")
    # Keep actual configuration with the raw source samples. No historic input is modified.
    config = batch / "prometheus.yml"
    config.write_text("""global:
  scrape_interval: 5s
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["capacity-control-plane:30080"]
""")
    config.chmod(0o644)
    run("docker", "run", "-d", "--name", "hello-dataset-prometheus", "--network", "kind",
        "-p", "127.0.0.1:19090:9090", "-v", f"{config}:/etc/prometheus/prometheus.yml:ro", "prom/prometheus:v3.5.0")
    run("curl", "--noproxy", "127.0.0.1", "-fsS", "--retry", "15", "--retry-delay", "1",
        "--retry-all-errors", PROMETHEUS + "/-/ready")
    qualified = True
    for workload in FILES:
        warmup, _ = launch_k6(batch / f"warmup-{workload}", FILES["constant"],
                              dict(schedule("constant", safe, 45), rate=safe // 5), route, raw=False)
        if pod()["metadata"]["name"] != name or pod()["status"]["containerStatuses"][0]["restartCount"]:
            raise RuntimeError("Replica changed before workload")
        if warmup["checks"]["fails"] or warmup.get("dropped_iterations", {}).get("count"):
            raise RuntimeError(f"Warm-up for {workload} did not pass")
        qualified = collect(batch, name, workload, route, safe) and qualified
        if pod()["metadata"]["name"] != name or pod()["status"]["containerStatuses"][0]["restartCount"]:
            raise RuntimeError("Replica changed during the batch")
    metadata["hardware"] = [line for line in metadata["hardware"].splitlines()
                            if re.match(r"^(Architecture|CPU\(s\)|Model name):", line)]
    print("::notice title=batch-config::" + json.dumps(metadata, separators=(",", ":")), flush=True)
    if not qualified:
        raise RuntimeError("Batch retained, but one or more datasets failed quality checks")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
