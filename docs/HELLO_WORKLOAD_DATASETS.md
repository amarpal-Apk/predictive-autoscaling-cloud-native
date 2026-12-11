# Hello workload datasets

[Hello workload datasets](../.github/workflows/hello-workload-datasets.yml) runs two independent batches on GitHub-hosted Linux. Workloads run sequentially within each batch. The two batches use isolated runners and clusters, so host variation remains observable. Each uses the same Git revision, demo profile, JVM/Tomcat configuration, single-replica Kind manifest, and five-second Prometheus scrape settings. The harness verifies the enforced CPU and memory limits and checks for a single pod, no HPA and no restarts. Remote CI remains paused.

## Profiles and rates

The ceiling comes from the [70 RPS conservative remote calibration](../experiments/results/hello-capacity-actions-48761382759.json). It is an experimental bound for this service and configuration.

| Workload | 180-second arrival schedule |
| --- | --- |
| Constant | 35 RPS for 180 seconds |
| Ramp-up | Start at 14 RPS, ramp to 35 over 60 seconds, then to 56 over 60 seconds, and hold 56 for the last 60 seconds |
| Spike | 14 RPS for 55 seconds, rise to 70 over 5 seconds, hold 70 for 20 seconds, return to 14 over 5 seconds and hold 14 for 95 seconds |
| Periodic | Three cycles, each rising from 14 to 56 RPS over 30 seconds and returning to 14 over 30 seconds |

Each workload has a separate 45-second warm-up at 14 RPS and a 30-second idle cooldown. The existing k6 scripts retain their original schedules and `/api/test` defaults. The hosted experiment opts into the new schedules and sets `TARGET_PATH=/api/hello`. k6 uses arrival-rate executors with 10 preallocated and at most 25 virtual users.

## Data and quality checks

Each CSV has 36 rows on a five-second UTC grid anchored to the k6 setup start marker. `offered_rps` is the mean configured arrival rate over the bin, and `k6_requests`, `failed_requests` and `dropped_iterations` are binned event counts. Zeros in event counts mean no such event was observed in a stream that reconciled with the k6 summary. Events outside the grid are counted in the run manifest. The CSV bins count completions or drops on observed event timestamps, so short boundary differences from offered arrivals are expected.

Prometheus reports a 15-second rolling business request rate and p95 histogram estimate, cumulative total requests, JVM usage, process CPU and ready scrape target count. Request and histogram queries filter the exact target URI, excluding Actuator traffic. The first rolling windows can include warm-up observations. The whole-run k6 p95 has a different measurement scope. Container memory uses the nearest cgroup sample within three seconds. Absent or nonfinite measurements are blank. The quality gate checks required metrics, one healthy target, nondecreasing Prometheus counters, finite data, monotonic five-second sampling, and agreement of the raw k6 totals with the summary. A failed check or drop marks the dataset invalid for the qualified batch, with the raw results retained.

## Artifacts and replay

After this workflow is available on the default branch, open **Actions → Hello workload datasets → Run workflow**. Each batch uploads an artifact named `hello-v1-<workflow-run>-<attempt>-b<batch>`. It contains the four named CSVs, pinned configuration and source revision, per-workload manifest and k6 JSON summary, compressed k6 samples, optional container samples and tool logs. Keep batch and workload IDs intact when combining runs. Use independent run IDs for train/validation/test splits. The source database-backed datasets and summaries remain at their original paths.
