# Final autoscaling evaluation test plan

The experiment compares fixed one-replica operation, CPU-based Kubernetes HPA, and the deployed Linear Regression controller on the database-independent `/api/hello` route. Each GitHub Actions Ubuntu runner builds an isolated, single-node Kind v1.32.2 cluster. A single build supplies the same checksum-verified, commit-tagged Order Service and predictor images to every runner. Grafana is excluded from the testbed. Application settings, CPU and memory limits, startup probes, and HPA parameters come from the lightweight manifests.

## Design

- Two independent runner blocks per workload. Each block runs all three modes sequentially. Mode order rotates by workload and block. Each trial starts with a fresh application namespace, one ready Order Service replica and isolated Prometheus and predictor history. Verify the observed mode before generating traffic.
- Recheck the archived 70 requests/s single-replica capacity in every runner block after 60 seconds of 5 RPS warm-up, using 60 seconds of measured traffic. Qualification requires at least 99% of planned attempts, zero failures and dropped iterations, P95 at or below 250 ms, one ready replica and zero container restarts and the enforced CPU and memory limits. A failing block keeps its evidence and does not enter the comparison.
- Generate load with the four existing k6 scripts against one Kubernetes Service, reached through a temporary NodePort inside the private Kind Docker network. Connection reuse is enabled in all phases and modes, matching the archived calibration. JVM and node initialization precede the trial, which includes a 100-second 5 RPS warm-up and a 110-second low-load cooldown. Keep the configured 1–2 replica range.
- The constant interval holds about 35 RPS. The ramp crosses the verified capacity gradually and reaches 140 RPS. The spike reaches 140 RPS in five seconds. The periodic trace reaches 140 RPS twice, with low traffic between peaks. 140 RPS is twice the verified safe reference and does not assume that 70 RPS is the hard saturation point.
- Measurements come from k6 raw points, the Kubernetes Deployment and Pod APIs, the Metrics Server API and the predictor's live status. The test keeps k6's actual exit status and raw samples even on failure. Experiments can contain failed requests without invalidating a matched block when the load generator itself completed.

## Measurement definitions

| Measure | Method |
| --- | --- |
| Offered and achieved rate | Integrate scheduled arrival rate, and divide successful completed requests by the scoring interval. Completions are attributed by their k6 timestamp. |
| Latency and SLA | Report mean, nearest-rank P95 and P99 from completed k6 HTTP duration (which excludes client connection setup), plus failed responses and dropped starts separately. Count a completed request once if failed or slower than 250 ms. Also report five-second windows whose P95 crossed 250 ms. |
| Scaling delay | First observed configured/ready second replica minus the first scheduled crossing of the 70 RPS reference. Negative values indicate lead. An observation is sampled about every five seconds. Report onset and readiness separately, and keep missing transitions blank. |
| Pod startup/readiness | Time from Kubernetes pod creation to the container running timestamp and first Ready condition observed. |
| Replica-seconds | Integrate sampled configured and ready replicas across scoring and recovery. Publish observation coverage and leave long sample gaps uninferred. |
| CPU and memory | Sum Metrics Server per-container CPU mCPU and working-set MiB over the active Order Service pods; publish core-window time-weighted means and coverage. |
| Forecast errors | Match unique issued forecasts to actual predictor telemetry at the exact 30-second target timestamp. Report coverage, MAE and RMSE alongside last-observation persistence evaluated on the same targets. Also score against scheduled offered demand averaged over the five seconds ending at the forecast target, matching the training label. Prometheus-observed rates can lag offered demand. |

The requested profile, error budget, controller and frozen forecast are held constant across the comparisons. HPA uses the checked-in 50% target against the 50m CPU request. The predictor uses its checked-in 30-second horizon and a verified 70 RPS reference with no additional capacity headroom. The two blocks are matched comparisons on shared hosted infrastructure. Interpret differences by workload and agreement between blocks. This design does not support population-level significance claims or conclusions about the PostgreSQL-backed business API or the local WSL2 runtime.

## Reproduce

After the workflow reaches `main`, dispatch **Final autoscaling evaluation** in GitHub Actions. Each block artifact contains designs, k6 samples and summaries, cluster/predictor telemetry, run metadata, and exit statuses. The separate image artifact includes a tarball and SHA-256 checksum. For each downloaded block give the analyzer the directory containing `calibration` and the three mode directories. Python 3.10+ and Matplotlib are required for analysis.

```bash
python experiments/research/analyze.py results/analysis results/blocks/*
```

Verify the prebuilt archive from the run before loading it. The archive contains both the commit-tagged image names and the lightweight runtime aliases used by the manifests.

```bash
sha256sum -c images.sha256
docker load -i images.tar.gz
```

## Demo release validation

The release runs the existing Kind regression, reactive and dashboard suites and a 30-minute continuous predictive soak on a disposable single-node Kind cluster. The soak verifies capacity, exercises the existing in-cluster periodic workload with three high/low phases, and samples Kubernetes, cgroup v2, Metrics Server, the predictor, both dashboard endpoints and Prometheus discovery. Use the [demo guide](DEMO_GUIDE.md) to repeat qualification and the full 30-minute test on the laptop. The laptop gate also includes Windows resource pressure, browser render and refresh during scaling, and a timed 15-minute walkthrough. Keep mode-switch and PostgreSQL smoke evidence separate from the Hello World workload results.
