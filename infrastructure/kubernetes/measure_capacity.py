"""Measure single-replica HTTP capacity with k6 inside the dedicated kind cluster."""

import argparse
import json
import math
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path


CONTEXT = "kind-mtech-order"
NAMESPACE = "mtech-order"
LATENCY_LIMIT_MS = 50
FAILURE_LIMIT = 0.01
MIN_DELIVERY = 0.99
ORDERS_PROBE = """
import json
from urllib.request import Request, urlopen

base = "http://order-service:8080"
body = json.dumps({"customerName": "Capacity test", "productName": "Benchmark item",
                   "quantity": 1}).encode()
request = Request(base + "/api/orders", data=body, headers={"Content-Type": "application/json"})
with urlopen(request, timeout=5) as response:
    order_id = json.load(response)["id"]
with urlopen(f"{base}/api/orders/{order_id}", timeout=5) as response:
    assert json.load(response)["id"] == order_id
print(order_id)
"""


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def kubectl(cluster, *args, timeout=60):
    config, context = cluster
    command = ["kubectl", "--kubeconfig", str(config), "--context", context, "-n", NAMESPACE, *args]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"kubectl {args[0]} failed ({result.returncode}): {result.stderr.strip()}")
    return result.stdout


def replica_snapshot(config):
    state = json.loads(kubectl(config, "get", "pods", "-l", "app=order-service", "-o", "json"))
    active = [pod for pod in state["items"] if not pod["metadata"].get("deletionTimestamp")]
    if len(active) != 1:
        raise RuntimeError(f"Expected exactly one order-service replica, found {len(active)}")
    pod = active[0]
    container = pod["status"]["containerStatuses"][0]
    if not container["ready"]:
        raise RuntimeError("The order-service replica is not ready")
    cpu = kubectl(config, "exec", pod["metadata"]["name"], "--", "cat", "/sys/fs/cgroup/cpu.stat")
    return {
        "pod": pod["metadata"]["name"],
        "uid": pod["metadata"]["uid"],
        "image_id": container["imageID"],
        "restarts": container["restartCount"],
        "cpu": {key: int(value) for key, value in (line.split() for line in cpu.splitlines())},
    }


def run_trial(config, path, rate, seconds, phase, output):
    before = replica_snapshot(config)
    start = utc_now()
    raw = json.loads(kubectl(
        config, "exec", "deployment/order-benchmark", "-c", "load", "--",
        "k6", "run", "--quiet", "-e", f"RATE={rate}", "-e", f"SECONDS={seconds}",
        "-e", f"TEST_PATH={path}", "/bench/capacity.js", timeout=seconds + 90,
    ))
    after = replica_snapshot(config)
    metrics = raw["metrics"]
    requests = int(metrics["http_reqs"]["values"]["count"])
    drops = int(metrics.get("dropped_iterations", {}).get("values", {}).get("count", 0))
    failed = int(metrics["http_req_failed"]["values"]["passes"])
    latency = metrics["http_req_duration"]["values"]
    p95 = latency["p(95)"]
    success_per_second = (requests - failed) / seconds
    stable = (before["uid"], before["restarts"]) == (after["uid"], after["restarts"])
    passed = (
        stable and requests > 0 and drops == 0 and failed / requests <= FAILURE_LIMIT
        and math.isfinite(p95) and p95 <= LATENCY_LIMIT_MS
        and requests >= rate * seconds * MIN_DELIVERY
    )
    cpu_delta = {key: after["cpu"][key] - value for key, value in before["cpu"].items()}
    result = {
        "type": "trial", "phase": phase, "started_utc": start, "path": path,
        "configured_rps": rate, "duration_seconds": seconds, "completed_requests": requests,
        "successful_rps": success_per_second, "failed_requests": failed,
        "dropped_iterations": drops, "p95_ms": p95, "p99_ms": latency["p(99)"],
        "stable_replica": stable, "passed": passed, "replica_before": before,
        "replica_after": after, "cpu_delta": cpu_delta, "k6_summary": raw,
    }
    output.write(json.dumps(result, allow_nan=False) + "\n")
    output.flush()
    print(f"{path} {phase}: {rate} offered RPS, {success_per_second:.1f} successful RPS, "
          f"p95 {p95:.1f} ms, {failed} failures, {drops} drops, passed={passed}", flush=True)
    if not stable:
        raise RuntimeError("Order-service pod restarted or changed during the trial")
    time.sleep(3)
    return result


def measure_endpoint(config, path, maximum, output):
    def trial(rate, seconds, phase):
        return run_trial(config, path, rate, seconds, phase, output)

    trial(25, 15, "warm-up")
    passed_rates, failed_rates = [], []
    for rate in [n for n in (100, 250, 500, 1000, 1500) if n < maximum] + [maximum]:
        if not trial(rate, 20, "screen")["passed"]:
            failed_rates.append(rate)
            break
        passed_rates.append(rate)
    if not passed_rates:
        for rate in (50, 25):
            if rate >= min(failed_rates, default=maximum):
                continue
            if trial(rate, 20, "screen")["passed"]:
                passed_rates.append(rate)
                break
            failed_rates.append(rate)

    for _ in range(3):
        if not passed_rates or not failed_rates:
            break
        low, high = max(passed_rates), min(failed_rates)
        rate = ((low + high) // 50) * 25
        if not low < rate < high:
            break
        result = trial(rate, 20, "refine")
        (passed_rates if result["passed"] else failed_rates).append(rate)

    confirmed, confirmations = None, []
    for rate in sorted(passed_rates, reverse=True):
        runs = []
        for _ in range(2):
            result = trial(rate, 40, "confirm")
            if not result["passed"]:
                failed_rates.append(rate)
                break
            runs.append(result)
        if len(runs) == 2:
            confirmed, confirmations = rate, runs
            break
    summary = {
        "type": "endpoint_result",
        "path": path,
        "highest_confirmed_rps": confirmed,
        "lowest_failed_rps": min(failed_rates) if failed_rates else None,
        "confirmation_trials": [{
            key: row[key] for key in ("successful_rps", "p95_ms", "p99_ms", "failed_requests",
                                      "dropped_iterations", "cpu_delta")
        } for row in confirmations],
    }
    output.write(json.dumps(summary) + "\n")
    output.flush()
    print(json.dumps(summary), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kubeconfig", type=Path, required=True)
    parser.add_argument("--context", default=CONTEXT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--maximum-rps", type=int, default=2000, choices=range(100, 2001),
                        metavar="100..2000")
    args = parser.parse_args()
    config = (args.kubeconfig, args.context)
    with args.output.open("x", encoding="utf-8") as output:
        initial = replica_snapshot(config)
        order_id = int(kubectl(config, "exec", "deployment/order-benchmark", "-c", "probe",
                               "--", "python", "-c", ORDERS_PROBE).strip())
        settings = {
            "type": "environment", "started_utc": utc_now(), "context": args.context,
            "replica": initial, "p95_limit_ms": LATENCY_LIMIT_MS,
            "max_http_failure_rate": FAILURE_LIMIT, "max_drops": 0,
            "minimum_delivery_fraction": MIN_DELIVERY, "max_screened_rps": args.maximum_rps,
            "order_id": order_id,
        }
        output.write(json.dumps(settings) + "\n")
        output.flush()
        for path in ("/api/test", f"/api/orders/{order_id}"):
            measure_endpoint(config, path, args.maximum_rps, output)


if __name__ == "__main__":
    main()
