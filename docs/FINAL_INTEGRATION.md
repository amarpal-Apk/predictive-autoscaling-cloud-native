# Final integration and demonstration readiness

**Local live readiness is unverified.** The available execution environment is Linux with disposable GitHub-hosted Kind clusters. The target is the Windows 11 Intel Core i5-8265U laptop with 8 GB RAM, WSL2 and a single K3s node. Apply the [laptop startup, preflight and timed sequence](DEMO_GUIDE.md) and save the local gate results before declaring the project demo-ready. Use the [recorded fallback](DEMO_GUIDE.md#recorded-results-fallback) if the laptop cannot complete the rehearsal.

## Preservation audit

Release preparation started from `main` at `77be98d`. The Order Service source, Java build and image inputs, Python runtime/model inputs, PostgreSQL configuration, k6 scenarios, historical datasets and new research files match that baseline. Demo commands use the existing database-free Spring profile and the Kubernetes Service. They leave PostgreSQL resources, secrets and volumes intact.

| Check | Release evidence |
| --- | --- |
| Java business APIs and PostgreSQL | The source retains order creation, lookup, listing and validation and the full-mode datasource/repositories. The hosted integration exercises PostgreSQL-backed create, fetch, list, validation and readiness separately from demo traffic. |
| Exact Hello World endpoint | `GET /api/hello` returns `Hello World!`. Code and the existing smoke load verify the exact body. |
| Historical and current data | Existing datasets and reports remain in `experiments/`. The [current matched trials](../experiments/evaluation/20261212T094046Z-48958992647/) include CSVs, k6 summaries, graphs and receipts. |
| Control and dashboards | The hosted workflows use k6 → Service → Order Service → Prometheus → Linear Regression → Python controller → scale subresource. The integration suites check HPA, FIXED, exclusivity, the native HTML dashboard, and optional provisioned Grafana. |
| Build and image provenance | The [checksum-verified commit-tagged archives](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647/artifacts/16610645567) supply prebuilt application images. The release leaves both image build contexts unchanged. Use the artifact while available or rebuild remotely. |

## Final GitHub Actions status

The final [Lightweight Kubernetes run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48967334981) passed regression, reactive, and dashboard at test revision `996d478`. The updated high-rate test jobs keep the frozen application configuration and existing k6 container limits. Their prep allocates additional VUs to reduce missed starts during transitions. The final run also saved [prebuilt deployment images](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48967334981/artifacts/16614077741). The separate tagged research image archive includes its SHA-256 checksum. Local code checks passed 23 prediction/controller and 13 training tests. The target laptop gate remains open.

## Hosted application and controller checks

The passing regression job in [run 48963541216](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48963541216) exercised Service traffic and Prometheus discovery at one and two replicas, rejected an unauthorized scale write, then applied real scale-up and scale-down. A second replica was observed Ready 52 seconds after the recorded scale request. The stale-telemetry check held two replicas until data recovered. A separate explicit forecast replay against the real Kubernetes API forced a scale-up with a 75 RPS fixture forecast and 20 RPS fixture current rate. This verifies that the forecast path can write under the right inputs. It does not count as a live forecast success in the research comparison.

The same job verified the exact Hello World endpoint, then switched a disposable deployment to the default PostgreSQL profile. Normal create, lookup, listing, bad input rejection, missing ID behavior, health, database readiness and metrics passed. The 70 RPS one-replica qualification issued 4,200 requests, with 23.68 ms P95 and zero failures/drops. Resource snapshots for the application containers including Grafana and k6 measured 80m CPU and 261 MiB working set with one replica, and 119m CPU and 398 MiB with two. These are sampled working sets, separate from limits and OS overhead. [Regression receipts](../experiments/rehearsals/20261212T103047Z-48963541216/integration/) · [Release build archive](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48963541216/artifacts/16612552329)

## Hosted browser check

The HTML dashboard observed 1 → 2 → 1 ready replicas, displayed starting and running pods, aligned forecasts to their 30-second targets, and recovered after disconnect. Desktop and 390 px browser checks reported zero errors. Grafana first rendered in 2.64 seconds with 117 successful data query batches over 80.59 seconds, zero browser errors and zero OOM events. Grafana measured 13m CPU and 95 MiB working set at the recorded snapshot. The resource cgroup recorded 107 throttled active periods out of 415 during the browser check. The load issued 3,601 requests with zero failures or drops. The HTML route remained available after Grafana was removed. [Recorded outputs](../experiments/rehearsals/20261212T103047Z-48963541216/)

## Hosted 30-minute predictive stability test

[Run 48963509135](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48963509135) qualified one replica at 70 RPS (4,201 requests, 32.43 ms P95, zero failures or drops) and then ran one continuous k6 Job with three high/low cycles and a 140 RPS peak. The release reviewer passed all nine gates on the resulting data. This was an Ubuntu Kind run with Grafana enabled and PostgreSQL inactive. [Raw artifact](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48963509135/artifacts/16614165927) · [Checked-in receipt](../experiments/rehearsals/20261212T103309Z-48963509135-1/review.json)

| Measurement | Observed |
| --- | --- |
| Continuous k6 load | 1,800.0 s · 61,650 requests · 0 failures · 0 dropped starts |
| Request latency | 4.90 ms mean · 39.79 ms P95 · 78.63 ms P99 · 480.25 ms maximum |
| Predictive scaling and discovery | Three scale-ups and three scale-downs. Ready replicas followed 1 → 2 → 1 → 2 → 1 → 2 → 1; Prometheus saw both pods when ready. All scale-ups used the current-rate guard. |
| Startup and health | New Order Service containers started in 1 s. Added pods became Ready in 53–62 s. The monitored pods recorded zero restarts and OOM kills. |
| Working set and CPU | Peak sampled application sum 443.77 MiB and 393.97m. Including Metrics Server, 463.99 MiB and 397.56m. CPU and memory peaks occurred independently. |
| CPU quota throttling | Original Order Service 436/11,010 active periods. Added pods 753/1,107, 684/1,108 and 685/1,120. Predictor 559/3,704, Grafana 38/5,707, Prometheus 122/3,260 and k6 8/13,807. Totals are deltas over each container's sampled lifetime. |
| Freshness and forecast coverage | 354 of 362 probes reported fresh metrics, with 8.45 s P95 scrape age among fresh samples. 325 reported an available forecast. The longest sampler gap was approximately 5.00 s. |
| API and dashboard responsiveness | All 362 probes succeeded at each of application readiness, predictor status, HTML, and Grafana data-source health. Via the Kubernetes API proxy, P95 was 179 ms for predictor status, 177 ms for HTML and 191 ms for Grafana data-source health. These timings include command and proxy overhead. |

The hosted run passed its P95 gate, with a slower maximum request and notable CPU throttling during added-pod startup. Expect visible readiness delay under the frozen settings. The laptop gate remains necessary before deciding whether the optional components fit the local runtime.

## Reactive HPA integration retest

The first two attempts in [run 48963541216](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48963541216) failed in different places. The 70 RPS stage completed 13,296 requests and dropped four starts. The retry requested a second replica during the 5 RPS warm-up when measured CPU reached 60% of the CPU request. Both records are archived. The revised test waits for one ready replica after a longer low-load warm-up and gives high-rate k6 more VUs within the existing k6 CPU and memory limits. HPA target, stabilization settings, workload rates, application configuration and failure thresholds stay the same. [Reactive attempt 1](../experiments/rehearsals/20261212T103047Z-48963541216/reactive-attempt-1/) · [Reactive attempt 2](../experiments/rehearsals/20261212T103047Z-48963541216/reactive-attempt-2/) · [Release retest](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48965737172)

The revised HPA check completed 13,301 high-stage requests with zero failures or drops. Warm-up CPU stayed at 30%–48% of the requested CPU with one ready replica. The high phase crossed the 50% target and reached two ready replicas. Low load returned it to one. The suite verified Metrics Server availability and that only the relevant controller could modify replicas after each mode switch. The regression job in this same workflow run separately recorded four dropped starts with its earlier generator settings. The release applies the same larger VU allowance to that test while keeping its zero-drop gate. [HPA receipts and regression diagnostics](../experiments/rehearsals/20261212T105523Z-48965737172/)

## Model inference timing

A separate Python 3.12.14 Cloud microbenchmark replayed one six-sample window from the measured ramp-up trace through the frozen model. Thirty batches of 1,000 calls had a median batch-average of 2.94 μs per call and a P95 batch-average of 3.79 μs per call after 1,000 warm-up calls. This measures feature extraction and inference in process. The predictor API and browser measurements include additional work and are reported separately. [Timing receipt](../experiments/rehearsals/20261212T104227Z-cloud-inference/inference-timing.json)

## Academic conclusions

The matched study completed 24 trials and 225,750 scored requests, with zero failed requests and dropped iterations. Predictive, reactive and fixed modes recorded four, ten and zero 250 ms SLA violations, respectively. Predictive used 23% fewer configured replica-seconds than HPA overall, but used more CPU on all three dynamic profiles. First predictive scale-ups used the observed-rate guard after demand crossed the verified reference. The model reduced pooled RMSE against persistence but underperformed persistence on ramp-up. See the [matched study](EXPERIMENT_RESULTS.md) and [live forecast evaluation](research/LIVE_MODEL_EVALUATION.md).

## Local completion gate

| Requirement | What still requires the laptop |
| --- | --- |
| Environment | Confirm WSL2/systemd/cgroup v2, Windows and WSL RAM/disk pressure, the single Ready K3s node, Metrics API, images, healthy pods and browser localhost forwarding. |
| Capacity and stability | Requalify the selected candidate with the frozen cgroup/JVM/Tomcat baseline. Run and review continuous 30-minute evidence with repeated controller writes and ready-pod cycles, no unexpected restarts or OOM, and the documented latency/error/drop checks. |
| Dashboard and demonstration | Confirm live freshness and responsiveness during scaling. Rehearse the 15-minute sequence, including FIXED, HPA inspection or locally rehearsed HPA transition, and predictive scale-up and scale-down. Toggle Grafana only if planned. |
