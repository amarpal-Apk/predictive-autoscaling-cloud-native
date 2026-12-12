"""Review the collected demo stability data and fail if the live gates did not pass."""

import argparse
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def epoch(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def percentile(values, q):
    if not values:
        return None
    return round(sorted(values)[math.ceil(len(values) * q) - 1], 2)


def quantity(value, unit, factors):
    for suffix, multiplier in factors:
        if value.endswith(suffix):
            return float(value[:-len(suffix)]) * multiplier
    return float(value) * unit


def summarize_resources(rows):
    samples = defaultdict(list)
    total = {"cpu_m": [], "memory_mib": []}
    application = {"cpu_m": [], "memory_mib": []}
    for row in rows:
        aggregate = defaultdict(float)
        for resource in ("metrics", "system_metrics"):
            for pod in row.get(resource, {}).get("items", []):
                name = pod["metadata"]["name"]
                values = defaultdict(float)
                for container in pod["containers"]:
                    usage = container["usage"]
                    if resource == "system_metrics" and container["name"] != "metrics-server":
                        continue
                    values["cpu_m"] += quantity(usage["cpu"], 1000, (("n", 1e-6), ("u", .001), ("m", 1)))
                    values["memory_mib"] += quantity(usage["memory"], 2**-20, (("Ki", 2**-10), ("Mi", 1), ("Gi", 1024)))
                if values:
                    component = next((name for name in ("prediction-service", "order-service", "metrics-server",
                                                        "prometheus", "grafana", "demo-stability")
                                      if pod["metadata"]["name"].startswith(name + "-")), name)
                    samples[component].append(dict(values))
                    for key, value in values.items():
                        aggregate[key] += value
            if resource == "metrics" and aggregate:
                for key, value in aggregate.items():
                    application[key].append(value)
        if aggregate:
            for key, value in aggregate.items():
                total[key].append(value)
    return {
        "peak_observed_application_sum": {key: round(max(values), 2) if values else None
                                          for key, values in application.items()},
        "peak_observed_sum_including_metrics_server": {key: round(max(values), 2) if values else None
                                                       for key, values in total.items()},
        "per_pod_sample_p95": {name: {key: percentile([p[key] for p in values], .95) for key in values[0]}
                               for name, values in samples.items()},
    }


def report(directory, require_grafana=True):
    rows = [json.loads(line) for line in (directory / "samples.jsonl").read_text().splitlines()]
    summary = load(directory / "k6-summary.json")
    metrics = summary["metrics"]
    count = metrics["http_reqs"]["values"]["count"]
    failed = metrics["http_req_failed"]["values"]["passes"]
    drops = metrics.get("dropped_iterations", {}).get("values", {}).get("count", 0)
    duration = summary["state"]["testRunDurationMs"] / 1000
    latency = metrics["http_req_duration"]["values"]
    mode = load(directory / "initial-status.json")["scaling"]["operating_mode"]
    pods, groups, events = {}, defaultdict(list), {}
    for row in rows:
        for pod in row["pods"]:
            name = pod["name"]
            entry = pods.setdefault(name, {"created": pod["created"], "started": None, "ready": None,
                                           "restarts": 0, "oom": False})
            for c in pod["containers"]:
                entry["restarts"] = max(entry["restarts"], c["restartCount"])
                state = c["state"]
                if entry["started"] is None and state.get("running"):
                    entry["started"] = state["running"]["startedAt"]
                entry["oom"] |= any(x.get("terminated", {}).get("reason") == "OOMKilled"
                                    for x in (state, c.get("lastState", {})))
            for condition in pod["conditions"]:
                if condition["type"] == "Ready" and condition["status"] == "True" and entry["ready"] is None:
                    entry["ready"] = condition["lastTransitionTime"]
        for name, data in row["cgroups"].items():
            if isinstance(data, str):
                parsed = dict(line.split() for line in data.splitlines()[1:] if len(line.split()) == 2)
                if "nr_periods" in parsed:
                    groups[name].append(parsed)
        for event in row["prediction"].get("body", {}).get("scaling", {}).get("events", []):
            if event["result"] == "applied":
                events[event["timestamp"]] = event
    sequence = []
    for row in rows:
        if not sequence or row["ready"] != sequence[-1]:
            sequence.append(row["ready"])
    completed_cycles = sum(a == 2 and b == 1 for a, b in zip(sequence, sequence[1:]))
    up = sum(e["desired_replicas"] == 2 for e in events.values())
    down = sum(e["desired_replicas"] == 1 for e in events.values())
    max_gap = max(b["time"] - a["time"] for a, b in zip(rows, rows[1:]))
    fresh = [row["prediction"]["body"]["metrics_age_seconds"] for row in rows
             if row["prediction"].get("body", {}).get("metrics_fresh")]
    available = sum(row["prediction"].get("body", {}).get("prediction_available", False) for row in rows)
    seen_two_targets = any(len(targets) == 2 and all(t["value"][1] == "1" for t in targets)
                           for row in rows if (targets := row["targets"].get("body", {}).get("data", {}).get("result")))
    startup = {name: {**entry,
                       "start_seconds": epoch(entry["started"]) - epoch(entry["created"]) if entry["started"] else None,
                       "readiness_seconds": epoch(entry["ready"]) - epoch(entry["created"]) if entry["ready"] else None}
               for name, entry in pods.items() if name.startswith("order-service-")}
    http = {kind: {"count": sum("ms" in r[kind] for r in rows),
                   "p95_ms": percentile([r[kind]["ms"] for r in rows if "ms" in r[kind]], .95)}
            for kind in ("prediction", "dashboard", "grafana", "application")}
    cgroups = {name: {"periods": int(s[-1]["nr_periods"]) - int(s[0]["nr_periods"]),
                       "throttled_periods": int(s[-1]["nr_throttled"]) - int(s[0]["nr_throttled"]),
                       "throttled_usec": int(s[-1]["throttled_usec"]) - int(s[0]["throttled_usec"]),
                       "oom_kills": max(int(v.get("oom_kill", 0)) for v in s)}
               for name, s in groups.items() if len(s) >= 2}
    gates = {
        "full_30_minute_load": duration >= 1799 and rows[-1]["time"] - rows[0]["time"] >= 1795,
        "sample_continuity": max_gap <= 15,
        "latency_errors_and_drops": latency["p(95)"] <= 250 and failed == 0 and drops == 0,
        "no_oom_or_restarts": not any(p["oom"] or p["restarts"] for p in pods.values())
                              and not any(p["oom_kills"] for p in cgroups.values()),
        "fresh_forecast_available": bool(fresh) and available > 0,
        "replica_bounds": all(1 <= r["configured"] <= 2 and 0 <= r["ready"] <= 2 for r in rows),
        "repeated_predictive_scaling": mode == "PREDICTIVE" and up >= 3 and down >= 3 and completed_cycles >= 3,
        "discovery_of_two_reporting_pods": seen_two_targets,
        "http_surfaces": (
            http["prediction"]["count"] == len(rows)
            and all(r["dashboard"].get("body") is True for r in rows)
            and all(r["application"].get("body", {}).get("status") == "UP" for r in rows)
            and (not require_grafana or all(r["grafana"].get("body", {}).get("status") == "OK" for r in rows))
        ),
    }
    return {"gates": gates, "mode": mode, "duration_seconds": duration, "count": count, "failed": failed,
            "drops": drops, "k6_latency_ms": latency, "samples": len(rows), "max_gap_seconds": max_gap,
            "fresh_samples": len(fresh), "available_forecasts": available, "metrics_age_p95_seconds": percentile(fresh, .95),
            "ready_sequence": sequence, "applied_up": up, "applied_down": down, "events": list(events.values()),
            "startup": startup, "cgroups": cgroups, "http_via_kubectl_proxy": http, "resources": summarize_resources(rows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--without-grafana", action="store_true")
    args = parser.parse_args()
    result = report(args.directory, not args.without_grafana)
    (args.directory / "review.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["gates"], indent=2))
    raise SystemExit(0 if all(result["gates"].values()) else 1)
