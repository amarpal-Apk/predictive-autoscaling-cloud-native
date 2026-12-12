"""Run the existing hello workload against a dedicated demo stack and archive evidence."""

import argparse
import concurrent.futures
import json
from pathlib import Path
import subprocess
import time

ROOT = Path("infrastructure/kubernetes/lightweight")
NS = "predictive-autoscaling"
API = f"/api/v1/namespaces/{NS}/services/"
K6 = "demo-stability"
DURATION = 1800


def call(*args, data=None):
    return subprocess.check_output(args, input=data, text=True, timeout=210)


def k(*args, data=None):
    return call("kubectl", "-n", NS, *args, data=data)


def raw(path):
    start = time.monotonic()
    body = k("get", "--raw", path)
    return body, round(1000 * (time.monotonic() - start), 2)


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def apply(obj):
    k("apply", "-f", "-", data=json.dumps(obj))


def optional(func, *args):
    try:
        return func(*args)
    except (ValueError, subprocess.SubprocessError) as error:
        return {"error": str(error)}


def cgroups(pod):
    output = k("exec", pod, "--", "cat", "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/cpu.stat",
               "/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.events")
    return output


def deployment():
    return json.loads(k("get", "deployment", "order-service", "-o", "json"))


def mode(name, *args):
    call("bash", str(ROOT / "switch-mode.sh"), name, *args)


def wait_mode(expected):
    for _ in range(35):
        status = json.loads(raw(API + "prediction-service:8090/proxy/status")[0])
        if status["scaling"]["operating_mode"] == expected:
            return status
        time.sleep(2)
    raise RuntimeError(f"Mode did not become {expected}")


def calibrate(out, capacity):
    # Refuse to replace another operator's load Job or ConfigMap.
    if k("get", "job,configmap", "hello-smoke", "--ignore-not-found", "-o", "name").strip():
        raise RuntimeError("hello-smoke already exists. Inspect it before running qualification.")
    mode("FIXED")
    wait_mode("FIXED")
    pod = json.loads(k("get", "pod", "-l", "app=order-service", "-o", "json"))["items"][0]
    limits = cgroups(pod["metadata"]["name"])
    (out / "calibration-cgroups.txt").write_text(limits)
    quota, period = map(int, limits.splitlines()[0].split())
    memory = k("exec", pod["metadata"]["name"], "--", "cat", "/sys/fs/cgroup/memory.max").strip()
    if quota * 5 != period or memory != str(256 * 2**20):
        raise RuntimeError("Frozen Order Service limits were not enforced")
    template = (ROOT / "load.yaml").read_text()
    for rate, duration in ((5, 60), (capacity, 60)):
        manifest = (template.replace('value: "20"', f'value: "{rate}"')
                    .replace('value: "90s"', f'value: "{duration}s"')
                    .replace('value: "1"', f'value: "{int(rate * duration * .99)}"')
                    .replace('value: "false"', 'value: "true"'))
        k("apply", "-f", "-", data=manifest)
        try:
            k("wait", "--for=condition=complete", "job/hello-smoke", "--timeout=95s")
        finally:
            (out / f"calibration-{rate}rps.log").write_text(k("logs", "job/hello-smoke"))
            k("delete", "job,configmap", "hello-smoke", "--ignore-not-found")
    status = deployment()["status"]
    if status.get("readyReplicas") != 1:
        raise RuntimeError("Calibration did not finish with one ready replica")
    current = json.loads(k("get", "pod", pod["metadata"]["name"], "-o", "json"))
    if any(c["restartCount"] for c in current["status"]["containerStatuses"]):
        raise RuntimeError("Order Service restarted during qualification")
    node = json.loads(k("get", "nodes", "-o", "json"))["items"]
    if len(node) != 1:
        raise RuntimeError("The qualification receipt requires a single node")
    image = next(c["imageID"] for c in current["status"]["containerStatuses"] if c["name"] == "order-service")
    save(out / "capacity.json", {"verified_rps": capacity, "runtime": k("version", "-o", "json"),
                                 "profile": "demo", "connection_reuse": True,
                                 "node_uid": node[0]["metadata"]["uid"], "order_image_id": image})


def steady_job(out, capacity, minutes):
    seconds = minutes * 60
    high = capacity * 2
    pattern = [(120, 5), (5, high), (125, high), (5, 5), (345, 5)]
    if minutes == 5:
        pattern = [(30, 5), (5, high), (105, high), (5, 5), (155, 5)]
    stages = [dict(duration=f"{duration}s", target=target)
              for duration, target in pattern * (3 if seconds == DURATION else 1)]
    scenario = dict(executor="ramping-arrival-rate", startRate=5, timeUnit="1s",
                    stages=stages, preAllocatedVUs=20, maxVUs=50, gracefulStop="5s")
    scripts = {name: Path("load-tests/k6", name).read_text()
               for name in ("workload-target.js", "periodic-traffic.js")}
    scripts["stability.js"] = """
export {default, options, setup} from './periodic-traffic.js';
export function handleSummary(data) {
  return {stdout: 'DEMO_SUMMARY ' + JSON.stringify(data) + '\\n'};
}
"""
    if k("get", "job,configmap", K6, "--ignore-not-found", "-o", "name").strip():
        raise RuntimeError(f"{K6} already exists. Save its evidence before starting again.")
    apply({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": K6}, "data": scripts})
    env = {"BASE_URL": "http://order-service:8080", "TARGET_PATH": "/api/hello",
           "WORKLOAD_SCENARIO": json.dumps(scenario)}
    container = {"name": "k6", "image": "grafana/k6:0.57.0",
                 "args": ["run", "--quiet", "--summary-trend-stats=avg,p(95),p(99),max", "/scripts/stability.js"],
                 "env": [{"name": name, "value": value} for name, value in env.items()],
                 "resources": {"requests": {"cpu": "50m", "memory": "32Mi"},
                               "limits": {"cpu": "200m", "memory": "128Mi"}},
                 "volumeMounts": [{"name": "scripts", "mountPath": "/scripts", "readOnly": True}]}
    pod = {"automountServiceAccountToken": False, "restartPolicy": "Never", "containers": [container],
           "volumes": [{"name": "scripts", "configMap": {"name": K6}}]}
    save(out / "scenario.json", scenario)
    apply({"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": K6},
           "spec": {"backoffLimit": 0, "activeDeadlineSeconds": seconds + 240, "template": {"spec": pod}}})


def collect(out, minutes):
    deadline = time.monotonic() + minutes * 60 + 245
    tick = 0
    grafana_installed = bool(k("get", "svc/grafana", "--ignore-not-found", "-o", "name").strip())
    with (out / "samples.jsonl").open("w", buffering=1) as stream, concurrent.futures.ThreadPoolExecutor() as pool:
        while time.monotonic() < deadline:
            start = time.monotonic()
            at = time.time()
            paths = {"prediction": "prediction-service:8090/proxy/status",
                     "dashboard": "prediction-service:8090/proxy/dashboard",
                     "targets": 'prometheus:9090/proxy/api/v1/query?query=up%7Bjob%3D%22order-service%22%7D',
                     "application": "order-service:8080/proxy/actuator/health/readiness"}
            if grafana_installed:
                paths["grafana"] = "grafana:3000/proxy/api/datasources/uid/prometheus/health"
            probes = {name: pool.submit(optional, raw, API + path) for name, path in paths.items()}
            d = deployment()
            pods = json.loads(k("get", "pods", "-o", "json"))["items"]
            metrics = pool.submit(optional, raw, f"/apis/metrics.k8s.io/v1beta1/namespaces/{NS}/pods")
            kube_metrics = pool.submit(optional, raw, "/apis/metrics.k8s.io/v1beta1/namespaces/kube-system/pods")
            cgroup_samples = {p["metadata"]["name"]: pool.submit(optional, cgroups, p["metadata"]["name"])
                              for p in pods if tick % 6 == 0 and p.get("status", {}).get("phase") == "Running"}
            job = json.loads(k("get", "job", K6, "-o", "json"))
            data = {"grafana": {}}
            for name, task in probes.items():
                result = task.result()
                if isinstance(result, dict):
                    data[name] = result
                else:
                    body, latency = result
                    data[name] = {"ms": latency, "body": json.loads(body) if name != "dashboard" else
                                  ("Predictive Autoscaling" in body)}
            measured = metrics.result()
            measured_system = kube_metrics.result()
            row = {"time": at, "configured": d["spec"]["replicas"], "ready": d["status"].get("readyReplicas", 0),
                   "pods": [dict(name=p["metadata"]["name"], created=p["metadata"]["creationTimestamp"],
                                 labels=p["metadata"].get("labels", {}), conditions=p["status"].get("conditions", []),
                                 containers=p["status"].get("containerStatuses", [])) for p in pods],
                   "metrics": json.loads(measured[0]) if not isinstance(measured, dict) else measured,
                   "system_metrics": json.loads(measured_system[0]) if not isinstance(measured_system, dict) else measured_system,
                   "cgroups": {name: task.result() for name, task in cgroup_samples.items()}, **data}
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
            assert 1 <= row["configured"] <= 2 and row["ready"] <= 2
            for condition in job["status"].get("conditions", []):
                if condition["status"] == "True" and condition["type"] in ("Failed", "Complete"):
                    if condition["type"] == "Failed":
                        raise RuntimeError(f"Job failed: {condition}")
                    return
            tick += 1
            time.sleep(max(0, 5 - (time.monotonic() - start)))
    raise RuntimeError("Timed load Job did not finish")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capacity", type=int, default=70, choices=(60, 70), help="candidate to requalify")
    parser.add_argument("--minutes", type=int, default=30, choices=(5, 30))
    parser.add_argument("--mode", choices=("FIXED", "REACTIVE", "PREDICTIVE"), default="PREDICTIVE")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--qualify-only", action="store_true")
    actions.add_argument("--load-only", action="store_true", help="keep the currently selected mode")
    args = parser.parse_args()
    out = args.output
    out.mkdir()
    (out / "inputs.txt").write_text(call("git", "rev-parse", "HEAD") + k("version"))
    profile = json.loads(k("get", "cm", "order-service", "-o", "json"))["data"]["SPRING_PROFILES_ACTIVE"]
    overrides = deployment()["spec"]["template"]["spec"]["containers"][0].get("env", [])
    if profile != "demo" or any(item["name"] in ("SPRING_PROFILES_ACTIVE", "DB_HOST", "DB_PASSWORD")
                                for item in overrides):
        raise RuntimeError("Use the dedicated database-free demo deployment")
    if not args.load_only:
        calibrate(out, args.capacity)
        if args.qualify_only:
            return
        mode(args.mode, *([str(args.capacity), out.name] if args.mode == "PREDICTIVE" else []))
    initial = wait_mode(args.mode)
    if args.mode == "PREDICTIVE" and initial["scaling"]["safe_capacity_rps"] != args.capacity:
        raise RuntimeError("The active policy uses a different capacity from this workload")
    save(out / "initial-status.json", initial)
    steady_job(out, args.capacity, args.minutes)
    try:
        collect(out, args.minutes)
    finally:
        log = k("logs", f"job/{K6}")
        (out / "k6.log").write_text(log)
        for line in log.splitlines():
            if line.startswith("DEMO_SUMMARY "):
                save(out / "k6-summary.json", json.loads(line.removeprefix("DEMO_SUMMARY ")))
    if not (out / "k6-summary.json").exists():
        raise RuntimeError("Missing k6 summary")
    (out / "completed.txt").write_text("Load Job completed. Review the acceptance checks.\n")


if __name__ == "__main__":
    main()
