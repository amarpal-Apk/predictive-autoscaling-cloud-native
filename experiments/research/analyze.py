"""Derive matched-block tables and figures from archived k6 and Kubernetes evidence."""

import argparse
from collections import Counter
import csv
from datetime import datetime
import gzip
import json
import math
from pathlib import Path
from statistics import mean

MODES = ("FIXED", "REACTIVE", "PREDICTIVE")
WORKLOADS = ("constant", "ramp-up", "spike", "periodic")
COLORS = dict(zip(MODES, ("#475569", "#bd571a", "#126b72")))


def read(path):
    return json.loads(path.read_text())


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def write_csv(path, rows):
    if rows:
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def workload_segments(scenario):
    left = 0
    initial = scenario["startRate"]
    for stage in scenario["stages"]:
        right = left + int(stage["duration"][:-1])
        yield left, right, initial, stage["target"]
        left, initial = right, stage["target"]


def expected(segments, start, end):
    total = 0.0
    for left, right, old, new in segments:
        a, b = max(start, left), min(end, right)
        if b > a:
            midpoint_rate = old + (new - old) * ((a + b) / 2 - left) / (right - left)
            total += (b - a) * midpoint_rate
    return total


def crossover(segments, start, end, capacity):
    for left, right, old, new in segments:
        if left >= start and right <= end and new > capacity:
            return left if old >= capacity else left + (right - left) * (capacity - old) / (new - old)
    return None


def points(path):
    measurements = ("workload_start_ms", "http_req_duration", "http_req_failed", "dropped_iterations")
    result = {name: [] for name in measurements}
    with gzip.open(path, "rt") as stream:
        for line in stream:
            item = json.loads(line)
            if item["type"] == "Point" and item["metric"] in result:
                data = item["data"]
                result[item["metric"]].append((timestamp(data["time"]), data["value"]))
    return result


def quantity(value, units, default_factor=1):
    for suffix, factor in units:
        if value.endswith(suffix):
            return float(value[:-len(suffix)]) * factor
    return float(value) * default_factor


def resources(row, pod_names):
    values = [
        container["usage"]
        for item in (row["metrics"] or {}).get("items", [])
        if item["metadata"]["name"] in pod_names
        for container in item["containers"] if container["name"] == "order-service"
    ]
    if len(values) != len(pod_names) or not values:
        return None, None
    cpu = sum(quantity(v["cpu"], (("n", 1e-6), ("u", 1e-3), ("m", 1)), 1000)
              for v in values)
    memory = sum(quantity(v["memory"], (("Ki", 2**10), ("Mi", 2**20), ("Gi", 2**30)))
                 for v in values) / 2**20
    return cpu, memory


def percentile(values, quantile):
    return sorted(values)[math.ceil(len(values) * quantile) - 1] if values else None


def telemetry(samples, common, origin, segments):
    timeline, pods, forecasts, actuals = [], {}, {}, {}
    for row in samples:
        elapsed = row["time"] - origin
        status = row["predictor"] or {}
        scaling = status.get("scaling", {})
        active = []
        for pod in row["pods"]:
            metadata = pod["metadata"]
            if "deletionTimestamp" not in metadata:
                active.append(metadata["name"])
            info = pod["status"]
            condition = next((c for c in info.get("conditions", []) if c["type"] == "Ready"), {})
            pod_entry = pods.setdefault(metadata["uid"], {
                **common, "pod": metadata["name"],
                "created_seconds": timestamp(metadata["creationTimestamp"]) - origin,
                "started_seconds": None, "ready_seconds": None, "max_restarts": 0,
            })
            for c in info.get("containerStatuses", []):
                pod_entry["max_restarts"] = max(pod_entry["max_restarts"], c["restartCount"])
                if pod_entry["started_seconds"] is None and "running" in c["state"]:
                    pod_entry["started_seconds"] = timestamp(c["state"]["running"]["startedAt"]) - origin
            if condition.get("status") == "True" and pod_entry["ready_seconds"] is None:
                pod_entry["ready_seconds"] = timestamp(condition["lastTransitionTime"]) - origin
        cpu, memory = resources(row, set(active))
        stamp = status.get("sample_timestamp")
        actual = status.get("current_request_rate_rps")
        if status.get("metrics_fresh") and stamp and actual is not None:
            actuals[stamp] = actual
        if status.get("prediction_available") and stamp:
            forecasts[stamp] = (status["target_forecast_timestamp"], status["predicted_request_rate_rps"])
        timeline.append({
            **common, "observed_elapsed_seconds": elapsed,
            "offered_rps": expected(segments, elapsed, elapsed + 1),
            "observed_rps": actual, "sample_timestamp": stamp,
            "predicted_rps": status.get("predicted_request_rate_rps"),
            "forecast_target": status.get("target_forecast_timestamp"),
            "configured": row["configured"], "ready": row["ready"],
            "desired": scaling.get("desired_replicas"), "reason": scaling.get("reason"),
            "observed_mode": scaling.get("operating_mode"),
            "cpu_millicores": cpu, "memory_mib": memory,
        })
    forecasts = [
        {**common, "issued_seconds": timestamp(issued) - origin, "target_seconds": timestamp(target) - origin,
         "predicted_rps": estimate, "actual_rps": actuals.get(target), "persistence_rps": actuals.get(issued),
         "offered_rps": expected(segments, timestamp(target) - origin - 5, timestamp(target) - origin) / 5}
        for issued, (target, estimate) in sorted(forecasts.items())
    ]
    for pod in pods.values():
        for name in ("started", "ready"):
            value = pod[f"{name}_seconds"]
            pod[f"creation_to_{name}_seconds"] = value - pod["created_seconds"] if value is not None else None
    return timeline, list(pods.values()), forecasts


def integral(rows, key, start, end):
    result, covered = 0.0, 0.0
    for left, right in zip(rows, rows[1:]):
        width = min(end, right["observed_elapsed_seconds"]) - max(start, left["observed_elapsed_seconds"])
        # Do not impute across missed observation intervals.
        if width > 0 and left[key] is not None and right["observed_elapsed_seconds"] - left["observed_elapsed_seconds"] <= 12:
            covered += width
            result += width * left[key]
    return result, covered


def optional_mean(values):
    return mean(values) if values else None


def error_scores(errors):
    return (mean(abs(e) for e in errors), math.sqrt(mean(e * e for e in errors))) if errors else (None, None)


def paired_differences(summaries):
    outcomes = ("achieved_rps", "mean_ms", "p95_ms", "p99_ms", "failed", "dropped",
                "violations", "replica_seconds", "cpu_millicores", "memory_mib")
    blocks = {row["block"] for row in summaries}
    for block in sorted(blocks):
        rows = {row["mode"]: row for row in summaries if row["block"] == block}
        predictive = rows["PREDICTIVE"]
        for mode in ("FIXED", "REACTIVE"):
            baseline = rows[mode]
            differences = {}
            for field in outcomes:
                left, right = predictive[field], baseline[field]
                differences[field + "_delta"] = left - right if left is not None and right is not None else None
            yield {"block": block, "workload": predictive["workload"], "baseline": mode, **differences}


def summarize(directory, block, capacity):
    design = read(directory / "design.json")
    common = {"block": block, "workload": design["workload"], "mode": design["mode"]}
    samples = [json.loads(line) for line in (directory / "samples.jsonl").read_text().splitlines()]
    measurements = points(directory / "k6-points.json.gz")
    origin = measurements["workload_start_ms"][0][1] / 1000
    segments = list(workload_segments(design["scenario"]))
    start = design["core_start_seconds"]
    end = start + design["core_seconds"]
    recovery_end = segments[-1][1]
    timeline, pods, forecasts = telemetry(samples, common, origin, segments)

    def interval(key, begin, stop):
        return [(t, v) for t, v in measurements[key] if begin <= t - origin < stop]

    windows = []
    for begin in range(start, end, 5):
        stop = min(begin + 5, end)
        durations = interval("http_req_duration", begin, stop)
        failed = Counter(t for t, value in interval("http_req_failed", begin, stop) if value)
        slow = Counter(t for t, value in durations if value > design["sla_ms"])
        p95 = percentile([value for _, value in durations], .95)
        windows.append({
            **common, "seconds": begin, "offered_rps": expected(segments, begin, stop) / (stop - begin),
            "achieved_rps": (len(durations) - sum(failed.values())) / (stop - begin),
            "requests": len(durations), "failed": sum(failed.values()),
            "dropped": sum(value for _, value in interval("dropped_iterations", begin, stop)),
            "violations": sum((failed | slow).values()), "p95_ms": p95,
        })
    latencies = [value for _, value in interval("http_req_duration", start, end)]
    threshold = crossover(segments, start, end, capacity)
    scaled = next((r["observed_elapsed_seconds"] for r in timeline if r["configured"] == 2), None)
    second = next((r["observed_elapsed_seconds"] for r in timeline if r["ready"] == 2), None)
    scaled_down = next((r["observed_elapsed_seconds"] for r in timeline
                        if scaled is not None and r["observed_elapsed_seconds"] > scaled and r["configured"] == 1), None)
    predictive_events = {
        (event["timestamp"], event["previous_replicas"], event["desired_replicas"], event["reason"])
        for sample in samples
        for event in (sample["predictor"] or {}).get("scaling", {}).get("events", [])
        if event["result"] == "applied"
    }
    first_predictive_up = min((event for event in predictive_events if event[1:3] == (1, 2)), default=None)
    replica_s, coverage = integral(timeline, "configured", start, recovery_end)
    ready_s, ready_coverage = integral(timeline, "ready", start, recovery_end)
    cpu, cpu_coverage = integral(timeline, "cpu_millicores", start, end)
    memory, memory_coverage = integral(timeline, "memory_mib", start, end)
    matched = [f for f in forecasts if start <= f["target_seconds"] < end
               and f["actual_rps"] is not None and f["persistence_rps"] is not None]
    mae, rmse = error_scores([f["predicted_rps"] - f["actual_rps"] for f in matched])
    persistence_mae, persistence_rmse = error_scores([f["persistence_rps"] - f["actual_rps"] for f in matched])
    offered_pairs = [f for f in forecasts if start + 5 <= f["target_seconds"] < end
                     and f["persistence_rps"] is not None]
    offered_mae, offered_rmse = error_scores([f["predicted_rps"] - f["offered_rps"] for f in offered_pairs])
    offered_baseline_mae, offered_baseline_rmse = error_scores(
        [f["persistence_rps"] - f["offered_rps"] for f in offered_pairs])
    summary = {
        **common, "capacity_rps": capacity, "core_seconds": end - start, "offered_requests": expected(segments, start, end),
        "attempted_requests": len(latencies), "achieved_rps": sum(w["achieved_rps"] * 5 for w in windows) / (end - start),
        "mean_ms": optional_mean(latencies), "p95_ms": percentile(latencies, .95),
        "p99_ms": percentile(latencies, .99) if len(latencies) >= 100 else None,
        **{key: sum(w[key] for w in windows) for key in ("failed", "dropped", "violations")},
        "windows_p95_over_sla": sum(w["p95_ms"] is not None and w["p95_ms"] > design["sla_ms"] for w in windows),
        "capacity_crossing_seconds": threshold, "scale_up_seconds": scaled, "second_ready_seconds": second,
        "scale_up_during_warmup": scaled is not None and scaled < start,
        "predictive_applied_events": len(predictive_events),
        "predictive_first_up_reason": first_predictive_up[3] if first_predictive_up else None,
        "scale_down_seconds": scaled_down, "scale_request_delay_seconds": scaled - threshold if scaled is not None and threshold is not None else None,
        "ready_delay_seconds": second - threshold if second is not None and threshold is not None else None,
        "replica_seconds": replica_s, "replica_coverage_seconds": coverage,
        "ready_replica_seconds": ready_s, "ready_coverage_seconds": ready_coverage,
        "cpu_millicores": cpu / cpu_coverage if cpu_coverage else None, "cpu_coverage_seconds": cpu_coverage,
        "memory_mib": memory / memory_coverage if memory_coverage else None, "memory_coverage_seconds": memory_coverage,
        "forecast_pairs": len(matched), "forecast_possible_pairs": (end - start) // 5,
        "mae_rps": mae, "rmse_rps": rmse,
        "persistence_mae_rps": persistence_mae, "persistence_rmse_rps": persistence_rmse,
        "offered_forecast_pairs": len(offered_pairs), "offered_mae_rps": offered_mae, "offered_rmse_rps": offered_rmse,
        "offered_persistence_mae_rps": offered_baseline_mae, "offered_persistence_rmse_rps": offered_baseline_rmse,
    }
    return summary, timeline, pods, forecasts, windows


def figures(output, summaries, timelines, forecasts, windows):
    import matplotlib.pyplot as plt

    def setup(title):
        fig, axes = plt.subplots(4, 2, figsize=(13, 11), layout="constrained", sharex=True)
        fig.suptitle(title)
        return fig, axes

    for name, title in (("workload", "Actual and target-aligned predicted workload (requests/s)"),
                        ("replicas", "Order Service configured and ready replicas"),
                        ("latency", "Order Service k6 P95 by five-second window (ms)"),
                        ("resources", "Order Service CPU (mCPU) and memory (MiB)")):
        fig, axes = setup(title)
        for i, workload in enumerate(WORKLOADS):
            for j, block in enumerate(sorted({r["block"] for r in summaries if r["workload"] == workload})[:2]):
                ax = axes[i, j]
                ax.set_title(f"{workload} · {block}", fontsize=10)
                ax.grid(alpha=.22)
                twin = ax.twinx() if name == "resources" else ax
                for mode in MODES:
                    def select(rows):
                        return [r for r in rows if (r["workload"], r["block"], r["mode"]) == (workload, block, mode)]
                    data = select(timelines)
                    if not data:
                        continue
                    x = [r["observed_elapsed_seconds"] for r in data]
                    color = COLORS[mode]
                    if name == "workload":
                        pairs = select(forecasts)
                        ax.plot(x, [r["observed_rps"] for r in data], color=color, label=mode)
                        ax.plot([r["target_seconds"] for r in pairs], [r["predicted_rps"] for r in pairs], "--", color=color)
                        if mode == "FIXED":
                            ax.plot(x, [r["offered_rps"] for r in data], ":", color="black", label="Offered")
                    elif name == "replicas":
                        ax.step(x, [r["configured"] for r in data], where="post", color=color, label=mode)
                        ax.step(x, [r["ready"] for r in data], where="post", linestyle="--", color=color)
                        ax.set_yticks([0, 1, 2])
                    elif name == "latency":
                        data = select(windows)
                        ax.plot([r["seconds"] for r in data], [r["p95_ms"] for r in data], color=color, label=mode)
                    else:
                        ax.plot(x, [r["cpu_millicores"] for r in data], color=color, label=mode)
                        twin.plot(x, [r["memory_mib"] for r in data], "--", color=color)
                if j == 0:
                    ax.legend(loc="upper left", fontsize=7, ncol=2)
        fig.supxlabel("Seconds from k6 setup")
        fig.savefig(output / f"{name}.png", dpi=130)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("blocks", type=Path, nargs="+")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    results = [[], [], [], [], []]
    exclusions = []
    for block in args.blocks:
        try:
            if (block / "exit-status.txt").read_text().strip() != "0":
                raise ValueError("runner block failed")
            verdict = read(block / "calibration" / "verdict.json")
            if not verdict["qualified"]:
                raise ValueError("calibration failed")
            for mode in MODES:
                folder = block / mode.lower()
                if (folder / "k6-exit-status.txt").read_text().strip() != "0":
                    raise ValueError(f"{mode} k6 failed")
            matched = [summarize(block / mode.lower(), block.name, verdict["candidate_rps"]) for mode in MODES]
        except (OSError, ValueError, KeyError, IndexError) as error:
            exclusions.append({"block": block.name, "reason": str(error)})
            continue
        for result in matched:
            for index, value in enumerate(result):
                results[index].extend([value] if index == 0 else value)
    for filename, rows in zip(("trial-summary", "telemetry", "pod-readiness", "forecasts", "k6-windows"), results):
        write_csv(args.output / f"{filename}.csv", rows)
    write_csv(args.output / "paired-differences.csv", list(paired_differences(results[0])))
    write_csv(args.output / "excluded-blocks.csv", exclusions)
    if not results[0]:
        raise SystemExit("No complete matched blocks")
    figures(args.output, results[0], results[1], results[3], results[4])


if __name__ == "__main__":
    main()
