# Order Service capacity calibration

The [capacity workflow](../.github/workflows/order-capacity.yml) runs on GitHub-hosted Ubuntu with a disposable single-node Kind cluster. It loads the reviewed Order Service image with the demo profile, deploys one replica, and confirms the namespace has no HPA. k6 runs in a separate Docker container on the host, through a Kubernetes Service. The [manifest](../infrastructure/kubernetes/capacity-demo.yaml) sets 50m/128 MiB CPU and memory requests and 200m/256 MiB limits. The harness checks the actual CPU quota and memory ceiling through cgroup v2 before issuing load. The image and application configuration supply `-Xms32m -Xmx96m -XX:+UseSerialGC -XX:ActiveProcessorCount=1` and Tomcat 10 maximum/2 spare threads.

## Protocol and acceptance

1. Record the Git SHA, runner CPU information, deployment-apply-to-readiness time, enforced limits, and pre-load restart count. Startup time includes scheduling and readiness probing. An OOM kill or pre-load restart invalidates the setup.
2. Warm up at 5 RPS for 30 seconds. Screen at 10, 25, 50 and 100 RPS for 30 seconds each. Stop at the first failing stage. Above 100, screen 150, 200, 300 and 400 RPS only while the preceding passing stage stays below 70% of CPU quota and at or below 25 ms p95. The **extended** workflow adds a 45-second conditioning stage at 5 RPS before the existing 30-second qualification warm-up. Conditioning may show cold-start latency, but failed requests, body checks, dropped iterations, missed delivery or restarts still abort it. The extension rechecks 100 and 400 RPS on the new host, then offers 600, 800, 1,000, 1,200, 1,400, 1,600, 1,800, 2,000 and 2,400 RPS as headroom allows. It records the reason for stopping. The initial run supplies the already measured 10/25/50 RPS stages.
3. A stage passes with p95 ≤ 50 ms, ≤ 1% failed requests and body checks, ≥ 99% delivery, zero dropped iterations and no container restarts. Verify load-generator headroom using sampled CPU below 80% of one core, k6 VU observations, delivery and drop checks. A generator failure invalidates the capacity inference. CPU usage is relative to the 200m quota. Record raw cgroup sampling points and increments in throttled periods and time alongside JVM and container memory.
4. Confirm the highest passing stage for 60 seconds. Test a separate 60-second run at 70% of the confirmed rate, rounded down. Report that rate as safe only if it passes. A confirmed rate is the highest verified sustained rate in this test. If screening stopped for headroom or reached the tested ceiling, the absolute maximum remains unknown.

The run stores each k6 summary and log, stage resource samples, hardware and calibration JSON in an `order-capacity-<run>-<attempt>` Actions artifact. Open the run's **Artifacts** panel after completion. From the default branch, open **Actions → Order Service capacity → Run workflow**. Enable **Extended** to start the follow-up sweep. The feature branch also has a bounded validation trigger for changes to the test files.

## Initial sweep results

[Hosted run 48732188504](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48732188504) completed successfully on an x86-64, four-vCPU AMD EPYC 9V45 GitHub-hosted Ubuntu runner. Kind enforced 200m CPU and 256 MiB memory, with cgroup `cpu.max=20000 100000` and `memory.max=268435456`. The deployment took **29.786 seconds** from apply to ready.

**400 RPS** was the highest screened and confirmed offered rate. It was also the upper bound of the planned sweep, so that run did not measure the sustainable boundary above 400. The separate **280 RPS** safe-rate trial passed for 60 seconds, a 30% reduction from the confirmed rate. It is a remote lab recommendation for the demo endpoint only. No laptop or PostgreSQL workload capacity is inferred.

| Stage | Offered RPS | Achieved RPS | Avg ms | p95 ms | CPU % of quota | Throttled periods / total | Throttled ms | JVM peak MiB | Container peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| warmup | 5 | 5.03 | 1.536 | 2.206 | 18.1 | 27 / 281 | 1652.3 | 85.1 | 142.8 |
| screen-10 | 10 | 10.03 | 0.762 | 0.927 | 10.8 | 8 / 269 | 456.6 | 88.3 | 133.9 |
| screen-25 | 25 | 25.03 | 0.896 | 0.518 | 14.6 | 11 / 299 | 655.5 | 89.9 | 138.1 |
| screen-50 | 50 | 50.03 | 1.363 | 0.475 | 21.3 | 24 / 302 | 1420.7 | 91.6 | 140.9 |
| screen-100 | 100 | 99.93 | 2.093 | 13.926 | 31.5 | 55 / 310 | 3184.3 | 95.7 | 147.6 |
| screen-150 | 150 | 150.03 | 3.069 | 24.418 | 30.4 | 57 / 305 | 3586.2 | 96.4 | 144.4 |
| screen-200 | 200 | 200.03 | 0.430 | 0.202 | 14.8 | 4 / 306 | 387.9 | 94.1 | 143.4 |
| screen-300 | 300 | 300.02 | 0.229 | 0.189 | 17.7 | 1 / 307 | 61.5 | 94.0 | 143.0 |
| screen-400 | 400 | 400.02 | 0.239 | 0.177 | 21.5 | 3 / 307 | 119.8 | 93.9 | 143.2 |
| confirm-400 | 400 | 400.01 | 0.177 | 0.175 | 22.9 | 3 / 600 | 104.9 | 96.4 | 143.5 |
| safe-280 | 280 | 280.01 | 0.651 | 0.220 | 20.4 | 17 / 601 | 980.9 | 96.1 | 145.7 |

Every stage recorded zero failed requests, failed body checks, dropped iterations and restarts. The 400 RPS confirmation delivered 24,001 requests with generator CPU peaking at 11.03% of one core in the sampled window, and one active VU in the sampled gauge. This supports generator headroom at the tested rates. Variability across stages, including transient throttling, is visible in the table. These are individual screening runs followed by 60-second confirmations, so longer-run and host-to-host variability remain unmeasured.

The [checked-in measured summary](../experiments/results/hello-capacity-actions-48732188504.json) comes from the original artifact via read-only hosted recovery jobs. The original run retains the raw k6 summaries, cgroup samples and full hardware details. An [independent Cloud harness smoke](../experiments/results/hello-capacity-harness-smoke-20261211T065633Z.json) used 5 RPS with unenforced limits and is excluded from capacity selection.

## Extended sweep preflight

[Run 48760714601](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48760714601) enforced 200m CPU and 256 MiB memory on a four-vCPU AMD EPYC 9V74 hosted runner. Apply-to-ready took 46.81 seconds. At the initial 5 RPS warm-up it delivered 151 requests at 5.03 RPS, with 6.14 ms average and 53.36 ms p95. It recorded 45 throttled CPU periods out of 317 and 3,478.6 ms of cumulative throttled time. Sampled JVM and container peaks were 85.4 and 136.5 MiB. Generator CPU peaked at 0.94% of a core. No requests failed, no iterations dropped and the replica did not restart. The p95 exceeded 50 ms, so the harness stopped before screening. The [saved evidence](../experiments/results/hello-capacity-actions-48760714601.json) is an unsuccessful qualification, with no new capacity estimate. The follow-up adds conditioning time while retaining the fixed baseline and qualification threshold.

## Extended sweep results

[Hosted run 48761382759](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48761382759) used Architecture: x86_64; CPU(s): 4; Model name: AMD EPYC 9V74 80-Core Processor. The single replica was ready after **41.795 seconds** and the runner verified the configured 200m CPU quota and 256 MiB memory limit.

**100 offered RPS** passed the 60-second confirmation. The **70 RPS** headroom stage also passed for 60 seconds. The safety guardrail stopped escalation before 400 RPS. The 100 RPS screen passed the 50 ms p95 SLO at 44.33 ms, but exceeded the 25 ms escalation guardrail. The generator had sampled headroom: 4.93% of one core at the screen and 5.43% at the 100 RPS confirmation, with zero dropped iterations and failed requests. The run confirms 100 RPS for this host and duration. It did not establish a higher sustainable maximum.

| Stage | Offered RPS | Achieved RPS | Avg ms | p95 ms | HTTP failures | Bad checks | Drops | CPU % of quota | Throttled periods / total | Throttled ms | JVM peak MiB | Container peak MiB | Restarts | Generator CPU % of one core |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| prewarm | 5 | 5.00 | 5.505 | 40.938 | 0 | 0 | 0 | 24.3 | 65 / 472 | 5579.8 | 88.7 | 142.8 | 0 | 1.2 |
| warmup | 5 | 5.00 | 1.430 | 1.628 | 0 | 0 | 0 | 10.4 | 5 / 308 | 342.0 | 89.1 | 133.0 | 0 | 0.9 |
| screen-100 | 100 | 100.00 | 6.429 | 44.332 | 0 | 0 | 0 | 57.7 | 111 / 308 | 5778.3 | 93.2 | 142.1 | 0 | 4.9 |
| confirm-100 | 100 | 100.02 | 4.328 | 35.990 | 0 | 0 | 0 | 39.6 | 134 / 606 | 6247.8 | 94.9 | 150.7 | 0 | 5.4 |
| safe-70 | 70 | 70.02 | 0.604 | 0.462 | 0 | 0 | 0 | 14.2 | 10 / 603 | 758.1 | 95.0 | 145.6 | 0 | 3.9 |

The [measured summary](../experiments/results/hello-capacity-actions-48761382759.json) preserves the values emitted by the hosted runner. Use the original run artifact for the raw k6 summaries, logs and cgroup samples. Retain the original 400 RPS confirmation and 280 RPS recommendation as evidence for that host. Use 70 RPS as the more conservative remote planning rate across the two observed hosts. The difference in p95 and throttling under the same configured limits indicates run-to-run variability. These runs do not identify its cause.

## WSL2 demonstration check

Use a prebuilt image on one K3s replica with HPA and predictive control disabled. Verify that the selected container has the expected cgroup limits and is healthy. Forward the demo Service to a free port with `kubectl -n order-capacity port-forward service/order-service 18080:8080`. In another WSL2 terminal with k6 already installed, check the endpoint and use a short run such as:

```bash
curl -fsS http://127.0.0.1:18080/api/hello
BASE_URL=http://127.0.0.1:18080 OFFERED_RPS=5 STAGE_DURATION=15s \
  k6 run load-tests/k6/hello-capacity.js
```

Check p95, failed checks, drops, pod restarts, CPU throttling and memory, then stop k6. Increase to 10 RPS only if the 5 RPS check is stable and the laptop has headroom. Keep Docker Compose and K3s from competing for resources during the demo. The target laptop is an Intel i5-8265U with 4 cores, 8 logical processors, 8 GB RAM, Windows 11 and WSL2. Hosted Linux has a different CPU, OS scheduling, network path and memory envelope. Use the remote capacity as a lab measurement and validate the intended demo load on the laptop.
