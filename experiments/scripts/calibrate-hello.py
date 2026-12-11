"""Run one-replica capacity screens in the disposable Kind capacity cluster."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

KUBE = ("kubectl", "--context", "kind-capacity", "-n", "order-capacity")
TARGET = "http://capacity-control-plane:30080"
RATES = (10, 25, 50, 100, 150, 200, 300, 400)
EXTENDED_RATES = (100, 400, 600, 800, 1000, 1200, 1400, 1600, 1800, 2000, 2400)


def run(*args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()


def pod():
    items = json.loads(run(*KUBE, "get", "pods", "-l", "app=order-service", "-o", "json"))["items"]
    if len(items) != 1:
        raise RuntimeError("Expected exactly one Order Service pod")
    return items[0]


def sample(name):
    cgroup = run(
        *KUBE, "exec", name, "--", "sh", "-ec",
        "cat /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.current; "
        "wget -Y off -qO- http://127.0.0.1:8080/actuator/prometheus",
    ).splitlines()
    metric_start = next(i for i, line in enumerate(cgroup) if line.startswith("#"))
    cpu = {key: int(value) for key, value in (line.split() for line in cgroup[:metric_start - 1])}
    jvm = sum(float(line.rsplit(maxsplit=1)[-1]) for line in cgroup[metric_start:]
              if line.startswith("jvm_memory_used_bytes{"))
    return dict(cpu, monotonic=time.monotonic(), container_bytes=int(cgroup[metric_start - 1]),
                jvm_bytes=jvm)


def stage(output, name, rate, duration, label):
    summary = output / f"{label}.json"
    container = f"order-capacity-{label}"
    before = pod()["status"]["containerStatuses"][0]["restartCount"]
    samples = [sample(name)]
    generator_cpu = []
    script = Path("load-tests/k6/hello-capacity.js").resolve()
    with (output / f"{label}.log").open("w") as log:
        process = subprocess.Popen(
            ["docker", "run", "--name", container, "--network", "kind", "--user", "0:0",
             "-e", f"BASE_URL={TARGET}", "-e", "NO_PROXY=capacity-control-plane",
             "-e", "no_proxy=capacity-control-plane", "-e", f"OFFERED_RPS={rate}",
             "-e", f"STAGE_DURATION={duration}s", "-v", f"{script}:/workload.js:ro",
             "-v", f"{output}:/results", "grafana/k6:0.57.0", "run", "--quiet",
             f"--summary-export=/results/{summary.name}", "/workload.js"],
            stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + duration + 30
            while process.poll() is None:
                if time.monotonic() > deadline:
                    raise TimeoutError(f"{label} exceeded its deadline")
                time.sleep(4)
                samples.append(sample(name))
                if process.poll() is None:
                    usage = run("docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}", container)
                    if re.fullmatch(r"[0-9.]+%", usage):
                        generator_cpu.append(float(usage.rstrip("%")))
            if process.returncode != 0:
                raise RuntimeError(f"k6 failed during {label} with exit {process.returncode}")
        finally:
            subprocess.run(["docker", "rm", "-f", container], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=15, check=False)
            (output / f"{label}-samples.json").write_text(json.dumps(samples, indent=2) + "\n")
    if pod()["metadata"]["name"] != name:
        raise RuntimeError("Order Service pod changed during calibration")
    after = pod()["status"]["containerStatuses"][0]["restartCount"]
    metrics = json.loads(summary.read_text())["metrics"]
    first, last = samples[0], samples[-1]
    elapsed = last["monotonic"] - first["monotonic"]
    delta = {key: last[key] - first[key] for key in ("usage_usec", "nr_periods", "nr_throttled", "throttled_usec")}
    requests = metrics["http_reqs"]["count"]
    result = dict(
        stage=label, offered_rps=rate, achieved_rps=metrics["http_reqs"]["rate"],
        delivered_fraction=requests / (rate * duration), requests=requests,
        average_ms=metrics["http_req_duration"]["avg"], p95_ms=metrics["http_req_duration"]["p(95)"],
        failed_requests=metrics["http_req_failed"]["passes"],
        failed_checks=metrics["checks"]["fails"],
        dropped_iterations=metrics.get("dropped_iterations", {}).get("count", 0),
        cpu_percent_of_limit=delta["usage_usec"] / (elapsed * 1_000_000 * 0.2) * 100,
        throttle_periods=delta["nr_throttled"], cpu_periods=delta["nr_periods"],
        throttled_usec=delta["throttled_usec"],
        peak_sampled_container_bytes=max(item["container_bytes"] for item in samples),
        peak_sampled_jvm_bytes=max(item["jvm_bytes"] for item in samples),
        container_restarts=after - before,
        generator_peak_sampled_cpu_percent=max(generator_cpu, default=None),
        generator_peak_active_vus=metrics.get("vus", {}).get("max"),
    )
    result["pass"] = (
        result["p95_ms"] <= 50 and result["failed_requests"] / max(requests, 1) <= 0.01
        and result["failed_checks"] / max(requests, 1) <= 0.01
        and result["delivered_fraction"] >= 0.99 and result["dropped_iterations"] == 0
        and result["container_restarts"] == 0 and bool(generator_cpu)
        and max(generator_cpu) < 80
        and (result["generator_peak_active_vus"] is None or result["generator_peak_active_vus"] < 50)
    )
    print(json.dumps(result), flush=True)
    return result


def has_headroom(result):
    return result["cpu_percent_of_limit"] < 70 and result["p95_ms"] <= 25


def main(output, extended=False):
    output.mkdir(parents=True, exist_ok=True)
    report = {
        "git_sha": run("git", "rev-parse", "HEAD"), "hardware": run("lscpu"),
        "runner_environment": "GitHub-hosted Ubuntu when run by order-capacity.yml",
        "stages": [],
        "screen": "extended" if extended else "initial",
    }
    report_path = output / "calibration.json"
    try:
        started = time.monotonic()
        run(*KUBE, "apply", "-f", "infrastructure/kubernetes/capacity-demo.yaml")
        run(*KUBE, "rollout", "status", "deployment/order-service", "--timeout=180s", timeout=190)
        report["deployment_apply_to_ready_seconds"] = round(time.monotonic() - started, 3)
        if json.loads(run(*KUBE, "get", "hpa", "-o", "json"))["items"]:
            raise RuntimeError("Autoscaling must be disabled in the calibration namespace")
        status = pod()
        name = status["metadata"]["name"]
        if status["status"]["containerStatuses"][0]["restartCount"] != 0:
            raise RuntimeError("Order Service restarted during startup")
        quota, period, memory = run(
            *KUBE, "exec", name, "--", "cat", "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/memory.max"
        ).split()
        report["cgroup_limits"] = dict(quota=quota, period=period, memory=memory)
        if int(quota) * 5 != int(period) or int(memory) != 256 * 1024 * 1024:
            raise RuntimeError("Runner did not enforce the requested CPU and memory limits")
        if extended:
            prewarm = stage(output, name, 5, 45, "prewarm")
            report["stages"].append(prewarm)
            if any(prewarm[key] for key in ("failed_requests", "failed_checks", "dropped_iterations",
                                            "container_restarts")) or prewarm["delivered_fraction"] < 0.99:
                report["screen_stop"] = "prewarm_failed"
                raise RuntimeError("Pre-warm did not sustain low-rate traffic")
        report["stages"].append(stage(output, name, 5, 30, "warmup"))
        if not report["stages"][-1]["pass"]:
            report["screen_stop"] = "warmup_failed"
            raise RuntimeError("Warm-up did not meet validation criteria")
        highest = None
        report["screen_stop"] = "sweep_ceiling"
        for rate in EXTENDED_RATES if extended else RATES:
            previous = report["stages"][-1]
            if rate > 100 and not has_headroom(previous):
                report["screen_stop"] = "guardrail"
                report["first_untested_rps"] = rate
                break
            result = stage(output, name, rate, 30, f"screen-{rate}")
            report["stages"].append(result)
            if not result["pass"]:
                report["screen_stop"] = "stage_failed"
                report["failed_screen_rps"] = rate
                break
            highest = rate
        report["highest_screen_pass_rps"] = highest
        if highest is not None:
            confirmation = stage(output, name, highest, 60, f"confirm-{highest}")
            report["stages"].append(confirmation)
            if confirmation["pass"]:
                safe = max(1, int(highest * 0.7))
                safe_result = stage(output, name, safe, 60, f"safe-{safe}")
                report["stages"].append(safe_result)
                report["highest_confirmed_rps"] = highest
                if safe_result["pass"]:
                    report["safe_rps"] = safe
        if "safe_rps" not in report:
            raise RuntimeError("No safely confirmed single-replica capacity")
    finally:
        report_path.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--extended", action="store_true", help="Continue beyond the initial 400 RPS sweep")
    args = parser.parse_args()
    main(args.output.resolve(), args.extended)
