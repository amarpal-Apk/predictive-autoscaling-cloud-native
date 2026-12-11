# Milestone 5 Specification — Diverse Workload Generation and Dataset Collection

**Project:** Design and Development of an Intelligent API-Driven Cloud-Native Microservices Architecture with Predictive Autoscaling  
**Repository:** `D:\Mtech-project`  
**Prerequisites:** Milestones 3 and 4 completed; Milestone 4 forecasting evaluation is exploratory and does not establish predictive autoscaling performance.  
**Milestone status:** Run tooling implemented, workload runs pending  
**Primary outcome:** Produce four reproducible, validated, run-ID-qualified datasets for ramp-up, sudden-spike, repeated-burst, and variable traffic, together with k6 summaries, validation reports, run metadata, and experiment summaries.

## 1. Repository facts and constraints

Inspection of the current repository found:

- The Spring Boot order service exposes `/api/test` and Actuator Prometheus metrics at `/actuator/prometheus`.
- Prometheus scrapes job `order-service` every 5 seconds.
- Existing k6 scripts use `ramping-arrival-rate`, the `host.docker.internal:8080` default base URL, and an HTTP 200 check.
- Existing collectors use Prometheus HTTP queries, URL encoding, UTC ISO-8601 timestamps, a 5-second sampling cadence, and CSV output.
- Existing dataset names include `ramp-up-traffic.csv`, `spike-traffic.csv`, and `periodic-traffic.csv`. Milestone 5 must not reuse or overwrite those files.
- The order-service Micrometer configuration enables the HTTP request histogram and adds an `application=order-service` tag.
- Historical results and current untracked Milestone 4 artifacts must remain untouched.
- Python execution is through Docker; no Windows Python installation is required.

The actual available HTTP metric labels, particularly `uri` and `status`, must be verified by a preflight query before collection. Do not silently assume that a missing status label means there were zero failures.

## 2. Scope

### In scope

1. Reuse the existing Spring Boot service, Prometheus scrape configuration, k6 approach, and Prometheus collector conventions.
2. Provide four separate reproducible arrival-rate profiles.
3. Capture 5-second Prometheus samples with UTC timestamps and workload/run identifiers.
4. Preserve both time-series measurements and the aggregate k6 outcome.
5. Validate timestamps, expected sampling cadence, numeric values, missing data, and outputs without editing raw data.
6. Save each run to unique paths and refuse output collisions.
7. Record configured traffic separately from measured request rates and completed k6 requests.
8. Document exact Windows PowerShell and Docker commands and research limitations.

### Out of scope

- Changing the Spring Boot application, Prometheus configuration, Docker/Kubernetes architecture, or existing historical experiments.
- Editing `ml/forecast_constant_10m.py`, retraining models, or evaluating predictive autoscaling.
- Claiming configured arrival rate equals actual measured throughput.
- Combining simultaneous workloads or running multiple load generators against the service.
- Deleting, renaming, or overwriting existing datasets, scripts, or reports.
- Committing or pushing changes without explicit user confirmation.

## 3. Planned implementation files

Create these focused files in the implementation phase:

- `load-tests/k6/m5-ramp-up.js`
- `load-tests/k6/m5-spike.js`
- `load-tests/k6/m5-repeated-burst.js`
- `load-tests/k6/m5-variable.js`
- `experiments/scripts/collect-metrics-m5.py`
- `experiments/scripts/validate-m5-dataset.py`
- `experiments/scripts/run-k6-m5.ps1`

Do not edit existing k6 scripts, collectors, the M4 forecasting pipeline, or historical data as part of this milestone.

## 4. Workload profiles

All rates below are configured k6 iterations per second using `ramping-arrival-rate`, with one `/api/test` request per iteration. They are workload targets, not promises of achieved throughput. Each profile is run separately. Initial implementation settings should use `preAllocatedVUs: 10` and `maxVUs: 40`; a run that exhausts VUs or reports dropped iterations must be flagged and must not be described as having sustained the target rate.

| Workload | Start rate and stages | Active duration | Collector duration | Approx. CSV samples |
|---|---|---:|---:|---:|
| Ramp-up | Start 2 RPS; four 60-second stages ending at 5, 10, 15, and 20 RPS | 240 s | 300 s | 60 |
| Sudden spike | Start and hold 5 RPS for 120 s; raise to 25 RPS over 5 s; hold 25 RPS for 60 s; return to 5 RPS over 5 s; hold 5 RPS for 120 s | 310 s | 370 s | 74 |
| Repeated bursts | Four identical 80-second cycles: 30 s at 3 RPS; rise to 20 RPS over 5 s; hold 20 RPS for 10 s; return to 3 RPS over 5 s; recover at 3 RPS for 30 s | 320 s | 380 s | 76 |
| Variable traffic | Start at 3 RPS; eight 45-second stages ending at 3, 8, 14, 6, 18, 8, 12, and 3 RPS | 360 s | 420 s | 84 |

The collector duration is the scheduled active duration plus 60 seconds to capture a lead/tail buffer. Start collection first; launch k6 promptly after the collector reports its UTC start. Record actual collector and k6 start/end times. Approximate sample counts allow runtime and scheduling variation; never pad or fabricate samples.

Each k6 script must:

- Use the stated executor, start rate, stages, `timeUnit: '1s'`, and VU bounds.
- Make exactly one GET request to `${BASE_URL || 'http://host.docker.internal:8080'}/api/test` per iteration.
- Check for HTTP 200 and retain the standard k6 `http_reqs`, `http_req_failed`, `http_req_duration`, `checks`, `iterations`, and `dropped_iterations` summaries.
- Avoid sleeps in an arrival-rate executor.

## 5. Collector measurements and CSV contract

The parameterized collector accepts `--workload` and `--run-id`, uses:

- Prometheus URL `http://host.docker.internal:9090`.
- A workload-specific fixed collection duration from the table above.
- A 5-second sample interval and a monotonic scheduling clock.
- UTC-aware ISO-8601 timestamps.
- URL-encoded PromQL and finite request timeouts.
- Exclusive file creation; refuse collisions before collection starts.
- Row flushing during collection; preserve partial data if interrupted.
- Explicit warnings and blank values for failed or unavailable queries; never replace missing readings with zero.

The CSV must include the following fields (blank cells are missing values, not zero):

- `timestamp_utc`, `experiment`, `run_id`
- `request_rate_rps`: all HTTP endpoints under `job="order-service"`.
- `api_request_rate_rps`: exact `uri="/api/test"` series.
- `api_http_failures_rps`: non-2xx request counter rate for `/api/test`, using the verified Micrometer status label.
- `api_p95_latency_ms`: P95 from the `/api/test` request histogram.
- `request_p95_latency_ms`: P95 across HTTP endpoints for the service.
- `total_requests`: cumulative count for the service.
- `jvm_memory_mb`, `process_cpu_usage`, `system_cpu_usage`.

A zero API failure rate requires a usable rate from explicitly status-labelled API counters and no current non-2xx series, or a measured zero from an existing non-2xx series. An unavailable rate remains blank and produces a query warning.

Use the existing metric family `http_server_requests_seconds_count` for request rates/failure rates and `http_server_requests_seconds_bucket` for histogram quantiles. All PromQL selectors must include `job="order-service"`; API-only selectors must additionally include the exact verified `uri="/api/test"`. Document the precise PromQL in metadata or the validation report.

The rates above are Prometheus rolling `rate(...[1m])` estimates sampled every 5 seconds. They are not exact counts in each five-second interval. The CSV's service-wide rate may include non-API endpoints (including monitoring); the API-only series must remain separate.

## 6. Run IDs and output layout

Generate one UTC run ID per workload, e.g. `20261028T120000Z`. Use this same ID in every artifact for that run. Use the existing directory structure:

- Raw dataset: `experiments/datasets/<workload>-<RUN_ID>-traffic.csv`
- Raw k6 summary export: `experiments/results/<workload>-<RUN_ID>-k6-summary.json`
- k6 execution record: `experiments/results/<workload>-<RUN_ID>-k6-execution.json`
- Validation report: `experiments/results/<workload>-<RUN_ID>-validation.json`
- Run metadata: `experiments/results/<workload>-<RUN_ID>-metadata.json`
- Human-readable experiment summary: `experiments/results/<workload>-<RUN_ID>-summary.md`

Workload values are `ramp-up`, `spike`, `repeated-burst`, and `variable`. The implementation must check every intended output path before starting and use exclusive creation for new artifacts. Metadata updates replace the same run-specific metadata after collection or validation. If any path exists, stop before workload execution and request a different run ID. Never reuse the legacy names such as `ramp-up-traffic.csv` or `spike-traffic.csv`.

Run metadata and the readable summary must record:

- Workload/run ID, UTC timestamps, collector and k6 commands, script path, target URL, configured stage schedule, VU limits, and sampling interval.
- Collector/k6 start and end times and any start delay between them.
- k6 completed requests/iterations, dropped iterations, HTTP failure rate/count, checks, and latency percentiles where exported.
- CSV sample count, missing-value counts, request-rate/latency summaries, validation outcome, warnings, and interruptions.
- Configured rate stages separately from Prometheus measured rates and k6 completed request totals.
- Exact PromQL definitions and any verified or unavailable metric labels.

## 7. Preflight, run order, and Windows commands

Before each run:

1. Check `GET http://localhost:8080/api/test` for HTTP 200.
2. Check `GET http://localhost:9090/-/ready` for readiness.
3. Check `GET http://localhost:8080/actuator/prometheus` for the HTTP counter and histogram.
4. Query Prometheus for recent `job="order-service"` samples and verify the exact `/api/test` URI and status labels. Stop if a required metric/label is absent; do not generate a dataset with success-shaped missing columns.
5. Check every run-specific output path for collisions.
6. Run only one workload at a time; do not overlap k6 generators.

Open two PowerShell terminals at `D:\Mtech-project`. In Terminal A, set the same workload and unique ID that will be used in Terminal B, then start the collector:

```powershell
cd D:\Mtech-project
$workload = "ramp-up"
$runId = [DateTime]::UtcNow.ToString("yyyyMMdd'T'HHmmss'Z'")
docker run --rm `
  -v "${PWD}:/workspace" -w /workspace python:3.12-slim `
  python experiments/scripts/collect-metrics-m5.py `
  --workload $workload --run-id $runId
```

For the other workloads, set `$workload` in Terminal A to exactly one of `spike`, `repeated-burst`, or `variable` before starting the collector. Use a new run ID for each separate workload run.

Install or pull the pinned k6 image before starting the collector so the collection buffer is available for measurement.

```powershell
docker pull grafana/k6:0.57.0
```

After Terminal A prints its ready message, use the same workload and run ID in Terminal B:

```powershell
Set-Location D:\Mtech-project
$workload = "ramp-up"
$runId = "PASTE-THE-TERMINAL-A-RUN-ID"
.\experiments\scripts\run-k6-m5.ps1 -Workload $workload -RunId $runId
```

The launcher verifies the collector preflight record, checks the time remaining, and serializes M5 workload launches on the host. It writes an exclusive k6 execution record and publishes the raw summary without overwriting an existing file. The execution record preserves the actual Docker invocation, image, target URL, timestamps, and exit status. For this pinned legacy export, a complete successful summary can omit the unsampled dropped-iterations counter. The validator records when it interprets that omission as zero. An unavailable or malformed counter in other cases remains unknown.

On a freshly started service, make a successful request to `/api/test` and allow Prometheus to scrape the resulting series before starting the collector. The collector repeats the live preflight and records its findings.

Wait for both the collector and k6 to finish before validating and proceeding to the next workload. Do not use the example placeholder ID or assume the planned rate was achieved.

After each completed collector run:

```powershell
docker run --rm -v "${PWD}:/workspace" -w /workspace python:3.12-slim `
  python experiments/scripts/validate-m5-dataset.py `
  --workload $workload --run-id $runId
```

Run validation separately for each run. Keep k6 output and datasets even if validation fails; record the failure and do not silently repair raw data.

## 8. Validation requirements

The validator must read raw CSV without modifying it and create the run-specific validation report exclusively. It must check and report:

1. Expected header and non-empty dataset.
2. All timestamps parse as UTC-aware ISO-8601, strictly increase, and are not duplicated.
3. Intervals are approximately 5 seconds. Report missing intervals and outliers; flag any gap above 10 seconds and any interval outside 4–6 seconds.
4. Observed collection span and sample count versus the configured workload plus buffer. Report actual values; do not fabricate or pad rows.
5. Workload and run ID columns match the requested run.
6. All present numeric measurements are finite. Rates, latencies, memory, and CPU utilization must be non-negative. Explain that counters can reset; flag decreases in `total_requests`, do not rewrite them.
7. Missing cells by column, query warnings, API failure-rate availability, and whether required labels were verified. A missing value is never interpreted as zero.
8. K6 summary fields parse and are reported separately from configured rates and Prometheus rolling rates.
9. Prometheus API rate is independently checked from all-endpoint request rate. A difference is expected when other endpoints are called; do not add them together and report the sum as `/api/test` traffic.
10. Output paths are unique and the validation report corresponds to the requested run ID.

Validation outcome must be explicit (`passed`, `passed_with_warnings`, or `failed`) with reasons. A run with missing required metrics, failed preflight, missing k6 summary, invalid timestamps, or an unexplained sampling gap is not a clean dataset and must not be silently presented as such.

## 9. Limitations and interpretation

- Configured k6 arrival rates are targets. Actual completions may differ because of response time, VU limits, host capacity, network delay, or dropped iterations.
- Prometheus `rate(...[1m])` is a rolling one-minute estimate. It smooths fast transitions and is not an exact per-five-second count.
- Prometheus scrape cadence and collector sampling cadence are both 5 seconds, but query evaluation and scrape scheduling are not perfectly synchronized.
- Collector and k6 start sequentially; record the offset and interpret lead-in/warm-up samples accordingly.
- Monitoring requests may contribute to the all-endpoint service rate. Use the exact API URI series for workload traffic.
- One local service instance and a small set of runs do not establish production capacity, general forecasting accuracy, or autoscaling effectiveness.
- Do not modify or retune the Milestone 4 model in this milestone. Its performance claims remain limited to its existing data/evaluation.
- Future model evaluation must use these newly validated diverse datasets with chronological splits and no test leakage.

## 10. Review and safety

Before reporting completion:

- List the exact files changed and review `git status --short` and `git diff --check`.
- Confirm existing k6 scripts, collectors, datasets, summaries, and M4 outputs were not changed.
- Validate all four workload scripts with k6 inspection or another non-load syntax check; do not launch load from validation.
- Run collector/validator syntax and focused tests in Docker.
- Validate each real run's CSV and exported k6 summary; report failures and warnings without fabricating data.
- Do not stage, commit, push, delete, rename, or overwrite artifacts.

## 11. Acceptance criteria

Milestone 5 is complete only when:

- [ ] This specification was written after inspecting actual repository files and current Git status.
- [ ] Four independent k6 scripts implement the documented ramp-up, spike, repeated-burst, and variable profiles.
- [ ] The profiles' active durations, target rates/stages, VU limits, 5-second sampling, and expected output paths are explicit and reproducible.
- [ ] Application, Prometheus, request counter, histogram, URI, and status-label preflight checks pass before each run.
- [ ] Each workload has an independent unique run ID and no run overwrites an existing dataset or report.
- [ ] Four actual workload runs are performed separately; each preserves raw CSV, k6 summary, run metadata, validation report, and readable experiment summary.
- [ ] CSVs record UTC timestamps, service-wide and API-only measured rates, HTTP failure measurements, latency, and available JVM/CPU/counter Prometheus metrics.
- [ ] Validation reports document sample intervals, gaps/outliers, non-finite/negative values, missing cells, counter resets, query warnings, and measured-versus-configured rates.
- [ ] K6 aggregate request totals, HTTP failures/checks, dropped iterations, and latency percentiles are reported from actual exported summaries, not inferred from stage settings.
- [ ] Exact Windows PowerShell and Docker commands are documented and were used.
- [ ] Existing datasets, M4 model, and prior results are unchanged.
- [ ] Limitations are documented, with no claim that predictive autoscaling works.
- [ ] Git changes are reviewed; nothing is staged, committed, or pushed.

## 12. Execution plan

1. Review this specification, repository status, existing workload scripts, collectors, metric labels, and current output collisions.
2. Add the four dedicated k6 scripts using the exact profiles above; preserve existing scripts.
3. Add a parameterized M5 collector with strict preflight, Prometheus query definitions, unique output creation, and metadata recording.
4. Add a non-destructive validator and summary generator with explicit missing-data and gap reporting.
5. Validate script syntax without running load; check output-name collision handling.
6. Run each workload separately in two terminals, reusing one unique run ID between collector and k6.
7. Validate and preserve the CSV, k6 summary, metadata, validation report, and readable summary for every run.
8. Review all changes and report exact commands, outputs, validation results, actual versus configured traffic, limitations, and remaining issues.
9. Stop without staging or committing; request explicit approval before any Git write operation.
