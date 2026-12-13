"""Run a matched block of three policies against the Kubernetes Service."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

STACK = Path("infrastructure/kubernetes/lightweight")
NAMESPACE = "predictive-autoscaling"
PROXY = f"/api/v1/namespaces/{NAMESPACE}/services/prediction-service:8090/proxy"
METRICS = f"/apis/metrics.k8s.io/v1beta1/namespaces/{NAMESPACE}/pods"
SCRIPTS = {"constant": "constant-traffic.js", "ramp-up": "ramp-up.js",
           "spike": "spike-test.js", "periodic": "periodic-traffic.js"}
LOW = 5
WARMUP = 100
COOLDOWN = 110
CAPACITY = 70  # Candidate from archived calibration, verified again in each block.
SLA_MS = 250


def run(*args):
    return subprocess.check_output(args, text=True, timeout=250)


def kube(*args):
    return run("kubectl", "--request-timeout=20s", "-n", NAMESPACE, *args)


def get(*args):
    return json.loads(kube("get", *args, "-o", "json"))


def raw(path):
    return json.loads(kube("get", "--raw", path))


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def await_condition(check, timeout=100):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except subprocess.CalledProcessError:
            pass
        time.sleep(3)
    raise RuntimeError(f"Condition timed out: {check}")


def reset():
    run("kubectl", "delete", "namespace", NAMESPACE, "--ignore-not-found", "--timeout=120s")
    kube("apply", "-f", str(STACK / "order.yaml"))
    kube("apply", "-f", str(STACK / "base"))
    for deployment in ("order-service", "prometheus", "prediction-service"):
        run("kubectl", "-n", NAMESPACE, "rollout", "status", f"deploy/{deployment}", "--timeout=180s")
    kube("patch", "svc", "order-service", "--type=merge", "-p", json.dumps({
        "spec": {"type": "NodePort", "ports": [{"name": "http", "port": 8080,
                                              "targetPort": "http", "nodePort": 30080}]},
    }))
    await_condition(lambda: any(
        p["metadata"]["labels"].get("app") == "order-service" for p in get("pods")["items"]
    ) and any(p["metadata"]["name"].startswith("order-service-") for p in raw(METRICS)["items"]))


def schedule(workload, safe):
    high = 2 * safe
    patterns = {
        "constant": [(5, safe // 2), (155, safe // 2)],
        "ramp-up": [(100, high), (60, high)],
        "spike": [(5, high), (35, high), (5, LOW), (115, LOW)],
        "periodic": [(10, high), (25, high), (10, LOW), (35, LOW)] * 2,
    }
    core = patterns[workload]
    stages = [(WARMUP, LOW), *core, (5, LOW), (COOLDOWN - 5, LOW)]
    return dict(executor="ramping-arrival-rate", timeUnit="1s", startRate=LOW,
                preAllocatedVUs=20, maxVUs=50, gracefulStop="5s",
                stages=[dict(duration=f"{seconds}s", target=rate) for seconds, rate in stages]), sum(
                    seconds for seconds, _ in core)


def launch(directory, workload, scenario):
    return subprocess.Popen(
        ["docker", "run", "--rm", "--network", "kind", "--cpus", "0.2", "--memory", "128m",
         "--user", f"{os.getuid()}:{os.getgid()}",
         "-v", f"{Path('load-tests/k6').resolve()}:/scripts:ro", "-v", f"{directory.resolve()}:/out",
         "-e", "BASE_URL=http://research-control-plane:30080", "-e", "TARGET_PATH=/api/hello",
         "-e", f"WORKLOAD_SCENARIO={json.dumps(scenario)}", "-e", "K6_NO_CONNECTION_REUSE=false",
         "grafana/k6:0.57.0", "run", "--quiet", "--summary-trend-stats=avg,p(95),p(99),max",
         "--out", "json=/out/k6-points.json.gz", "--summary-export=/out/k6-summary.json",
         f"/scripts/{SCRIPTS[workload]}"],
        stdout=(directory / "k6.log").open("w"), stderr=subprocess.STDOUT,
    )


def sample():
    row = {"time": time.time()}
    deployment = get("deployment", "order-service")
    row.update(configured=deployment["spec"]["replicas"], ready=deployment["status"].get("readyReplicas", 0))
    row["pods"] = get("pods", "-l", "app=order-service")["items"]
    for key, path in (("predictor", PROXY + "/status"), ("metrics", METRICS)):
        try:
            row[key] = raw(path)
        except subprocess.CalledProcessError:
            row[key] = None
    return row


def trial(directory, workload, mode, scenario, core_seconds):
    directory.mkdir()
    save(directory / "design.json", {"workload": workload, "mode": mode, "scenario": scenario,
                                     "core_start_seconds": WARMUP, "core_seconds": core_seconds,
                                     "sla_ms": SLA_MS})
    with (directory / "samples.jsonl").open("w", buffering=1) as stream:
        process = launch(directory, workload, scenario)
        try:
            while process.poll() is None:
                started = time.monotonic()
                if mode:
                    row = sample()
                    stream.write(json.dumps(row, separators=(",", ":")) + "\n")
                    if not 1 <= row["configured"] <= (1 if mode == "FIXED" else 2):
                        raise ValueError(f"Unexpected replicas in {mode}: {row['configured']}")
                time.sleep(max(0, 5 - (time.monotonic() - started)))
        finally:
            if process.poll() is None:
                process.terminate()
            status = process.wait(timeout=30)
            (directory / "k6-exit-status.txt").write_text(f"{status}\n")
    if status:
        raise RuntimeError(f"k6 exited {status} in {directory}")


def main(output):
    workload = os.environ["WORKLOAD"]
    block = int(os.environ["BLOCK"])
    reset()
    trial(output / "calibration-warmup", "constant", None,
          {"executor": "constant-arrival-rate", "timeUnit": "1s", "rate": LOW,
           "duration": "60s", "preAllocatedVUs": 20, "maxVUs": 50}, 60)
    calibration = output / "calibration"
    trial(calibration, "constant", None,
          {"executor": "constant-arrival-rate", "timeUnit": "1s", "rate": CAPACITY,
           "duration": "60s", "preAllocatedVUs": 20, "maxVUs": 50}, 60)
    metrics = json.loads((calibration / "k6-summary.json").read_text())["metrics"]
    limits = kube("exec", "deploy/order-service", "--", "cat",
                  "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/memory.max").splitlines()
    quota, period = map(int, limits[0].split())
    # Same endpoint, connection policy, resource envelope and image as the trials.
    qualified = (quota * 5 == period and int(limits[1]) == 256 * 2**20
                 and metrics["http_reqs"]["count"] >= 0.99 * 60 * CAPACITY
                 and metrics["http_req_failed"]["value"] == 0
                 and metrics.get("dropped_iterations", {}).get("count", 0) == 0
                 and metrics["http_req_duration"]["p(95)"] <= SLA_MS
                 and get("deployment", "order-service")["status"].get("readyReplicas") == 1
                 and all(c["restartCount"] == 0 for p in get("pods", "-l", "app=order-service")["items"]
                         for c in p["status"]["containerStatuses"]))
    save(calibration / "verdict.json", {"qualified": qualified, "candidate_rps": CAPACITY,
                                       "minimum_count": 0.99 * 60 * CAPACITY, "p95_sla_ms": SLA_MS,
                                       "cpu_max": limits[0], "memory_max": limits[1],
                                       "connection_reuse": True})
    if not qualified:
        raise RuntimeError("70 RPS did not qualify on this runner")
    identity = json.loads(run("bash", "-c", """
        k() { kubectl -n predictive-autoscaling "$@"; }
        source infrastructure/kubernetes/lightweight/capacity-identity.sh
        capacity_identity
    """))
    save(calibration / "capacity.json", dict(identity, verified_rps=CAPACITY, profile="demo"))
    scenario, core = schedule(workload, CAPACITY)
    modes = ["FIXED", "REACTIVE", "PREDICTIVE"]
    shift = (list(SCRIPTS).index(workload) + block - 1) % 3
    modes = modes[shift:] + modes[:shift]
    if block == 2:
        modes.reverse()
    save(output / "order.json", modes)
    for mode in modes:
        reset()
        args = [str(calibration)] if mode == "PREDICTIVE" else []
        run("bash", str(STACK / "switch-mode.sh"), mode, *args)
        await_condition(lambda: raw(PROXY + "/status")["scaling"]["operating_mode"] == mode)
        assert get("deployment", "order-service")["spec"]["replicas"] == 1
        trial(output / mode.lower(), workload, mode, scenario, core)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
