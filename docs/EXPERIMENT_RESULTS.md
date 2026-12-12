# Predictive Autoscaling for Microservices — final research evaluation

**Predictive autoscaling did not anticipate any of the first demand crossings in this experiment.** It used 23% fewer configured replica-seconds in aggregate than reactive HPA and used fewer in seven of eight matched blocks, but its measured CPU consumption was higher than HPA's on the three dynamic workloads. Fixed one-replica operation served the tested traffic with zero 250 ms SLA violations. These results support a workload-dependent trade-off and do not establish a general latency or efficiency advantage for predictive scaling.

## Evidence

Hosted run [48958992647](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647) completed eight independent matched blocks and 24 trials. All eight blocks requalified the 70 RPS reference under the enforced 200m CPU and 256 MiB memory limits. Qualification P95 ranged from 9.79 to 37.88 ms with no failures or drops. The full trial summaries, including warm-up and cooldown, recorded 253,409 requests with zero failures or drops. During the scored intervals, k6 attempted all 225,750 scheduled requests with zero failed requests and zero dropped iterations. Fourteen requests took more than 250 ms, and none of the 768 five-second windows had P95 above that level.

The checked-in [datasets and graphs](../experiments/evaluation/20261212T094046Z-48958992647/) contain the 24 per-trial results, 5-second k6 windows, replica and resource telemetry, pod startup/readiness timings, forecast pairs and matched differences. The receipts include k6 JSON summaries, workload designs, image IDs, qualification outcomes and exit statuses. Full raw points and Kubernetes snapshots are in the hosted artifacts. The checksum-verified prebuilt images carry the experiment commit tag `2aec0e972588af3d9e32f628b64131f2457886e1`. [Image archive](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647/artifacts/16610645567) The earlier [connection-per-request qualification](../experiments/evaluation/20261212T093518Z-48958493166/) is kept separately. Seven of its eight blocks failed qualification, including one with P95 of 822 ms.

## Performance and resources

Rate, latency, replica-seconds and resource values below are medians of the two trials for each workload/mode. Because each cell has two observations, the median is their midpoint. SLA violations are totals across the two trials. CPU is summed Order Service mCPU sampled during the scoring interval. Memory is the equivalent working-set MiB. CPU and memory telemetry covered 84%–100% of each scoring interval. See the CSV for throughput, failures, drops and resource coverage by trial.

| Workload | Mode | Achieved RPS | Mean ms | P95 ms | P99 ms | Configured replica-s | CPU mCPU | Memory MiB | SLA violations |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Constant | Fixed | 34.53 | 1.77 | 1.33 | 43.73 | 269.73 | 42.70 | 138.07 | 0 |
| Constant | Reactive | 34.53 | 1.85 | 1.69 | 34.79 | 539.57 | 77.25 | 268.57 | 0 |
| Constant | Predictive | 34.53 | 2.05 | 1.36 | 43.58 | 269.76 | 44.80 | 137.98 | 0 |
| Ramp-up | Fixed | 97.81 | 3.76 | 31.29 | 65.52 | 269.81 | 67.99 | 138.40 | 0 |
| Ramp-up | Reactive | 97.81 | 3.32 | 21.61 | 61.19 | 539.54 | 98.93 | 274.25 | 0 |
| Ramp-up | Predictive | 97.81 | 5.90 | 46.16 | 81.50 | 414.80 | 152.09 | 205.49 | 4 |
| Spike | Fixed | 38.75 | 15.82 | 63.59 | 85.10 | 269.66 | 55.35 | 141.31 | 0 |
| Spike | Reactive | 38.75 | 17.62 | 77.66 | 115.85 | 496.80 | 96.58 | 273.99 | 3 |
| Spike | Predictive | 38.75 | 14.21 | 62.34 | 83.48 | 514.66 | 142.53 | 233.53 | 0 |
| Periodic | Fixed | 64.06 | 4.32 | 32.37 | 57.71 | 269.64 | 60.01 | 140.73 | 0 |
| Periodic | Reactive | 64.06 | 7.45 | 49.22 | 77.50 | 539.42 | 97.89 | 275.77 | 7 |
| Periodic | Predictive | 64.06 | 7.67 | 44.91 | 72.05 | 419.67 | 170.07 | 245.63 | 0 |

- **Latency and SLA.** Predictive P95 beat reactive in six of eight matched blocks and fixed in two of eight. Predictive had four SLA violations, all on ramp-up. Reactive had ten, on spike and periodic. Fixed had zero. The low violation count limits conclusions from individual tail events.
- **Replica use and resources.** Predictive stayed at one replica on both constant trials and HPA scaled to two during warm-up in every workload. Predictive used less memory than reactive in all four workload medians. Its dynamic-workload CPU was higher than reactive and fixed. Because throughput was equal, fewer replica-seconds did not translate into lower CPU consumption. The study did not isolate the causes of the CPU difference.

## Scaling response and readiness

The table gives seconds after the first crossing of the **scheduled** 70 RPS rate. Predictive stayed at one replica on constant traffic, which never crossed the reference.

| Workload | First predictive scale request | First second replica ready | Reason in both trials |
| --- | ---: | ---: | --- |
| Ramp-up | +12 to +22 s | +52 to +62 s | Current-rate guard |
| Spike | +22 s | +77 to +82 s | Current-rate guard |
| Periodic | +10 to +15 s | +60 to +65 s | Current-rate guard |

Reactive HPA requested a second replica 25–45 seconds after k6 startup, while all scenarios were still at the common 5 RPS warm-up rate. It was already ready by the first scheduled crossing on every dynamic workload. This early scale-out cannot be attributed to advance knowledge of the workload. The test retained it as observed behavior rather than resetting the HPA mid-trial.

Across the 14 added pods, Kubernetes reported a running container within 0–1 seconds of pod creation and a Ready condition after 40–57 seconds. On both spike trials the predictive second replica became ready after the 35-second peak plateau had ended. The 30-second forecast horizon was also shorter than the observed creation-to-ready intervals. [Replica charts](../experiments/evaluation/20261212T094046Z-48958992647/replicas.png)

## Method

Each hosted block reused the existing constant, ramp-up, spike, or periodic k6 script through the Kubernetes Service. The trial held the versioned application images, Java and resource configuration, endpoint, connection policy and arrival schedule fixed. Each mode started with one ready replica. A 100-second low-load warm-up preceded the scored interval and a 110-second cooldown followed it. The archived safe 70 RPS reference was requalified inside every included Kind cluster. The peak of 140 RPS tested behavior beyond that safe reference. The experiment does not establish the saturation point. [Test plan](TEST_PLAN.md)

Compare the modes within the same runner block. The request SLA was 250 ms for client-measured HTTP duration. Failed completions count as violations and dropped arrivals are reported separately. Replica-seconds include the cooldown and telemetry coverage is recorded. A forecast was evaluated against the observed rate at its exact target timestamp. [Model evaluation](research/LIVE_MODEL_EVALUATION.md)

## Scope and limitations

The experiment measures the database-independent `/api/hello` endpoint in a temporary Kind cluster on GitHub-hosted Linux. Earlier PostgreSQL-backed results describe a different endpoint and dependency path and remain in their original archives. The final WSL2/K3s rehearsal and capacity measurement are separate from these findings.

There are two runner blocks per workload. Hosted CPU frequency, contention and pod placement can vary. Replica transitions are observed on a roughly five-second cadence, and Metrics Server samples summarize earlier windows. Confidence intervals or broad performance claims would require more repeated blocks. Connection reuse preserves the qualified request transport and can make replica load uneven because existing TCP connections stay bound to their selected backend.

The model uses past request-rate telemetry. A first sudden spike supplies no leading evidence. Scrape lag, the rolling request-rate window, the cadence of decisions and pod readiness add delay. A forecast that rises after a spike starts can still produce a useful scale action, but it cannot establish advance warning. Periodic traffic can provide trend evidence, though a model trained on different workloads can still miss phase changes or keep replicas running into the trough.

## Release rehearsal evidence

The [release validation record](FINAL_INTEGRATION.md) covers stability and application preservation. The 30-minute release rehearsal, earlier matched study and PostgreSQL business smoke have separate protocols.
