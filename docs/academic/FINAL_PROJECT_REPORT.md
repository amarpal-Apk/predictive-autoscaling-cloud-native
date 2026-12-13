# Predictive Autoscaling for Microservices Using Machine Learning

## 1. Title page and project metadata

| Field | Detail |
| --- | --- |
| Project type | M.Tech final-year academic project |
| Student name | [Confirm full name for institutional submission] |
| Student ID | 2022wb15543 |
| Supervisor | Sharan Patil |
| Organization | Wipro Technologies, WASE |
| Degree-awarding institution | [Confirm university and required wording] |
| Submission term | [Confirm term and date] |
| Project repository | [predictive-autoscaling-cloud-native, draft PR #19](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/pull/19) |

## 2. Abstract

This project implements and evaluates a Kubernetes autoscaler for a Spring Boot Order Service. A lightweight linear regression model forecasts demand 30 seconds ahead using recent request rates. A separate controller combines the forecast with observed demand, verifies the deployment's safe capacity and regulates the number of replicas. An eight-block matched study compared fixed, CPU-reactive and predictive operation across four workloads and 24 trials. The 225,750 scored requests completed with zero failures or dropped iterations. Predictive used 23% fewer configured replica-seconds than reactive HPA in aggregate and had lower P95 latency in six blocks. It used more measured CPU on the dynamic workloads. Fixed one-replica operation also served the tested traffic with zero violations of the 250 ms threshold. Every first dynamic predictive scale-up followed the current-rate guard, and pod readiness exceeded the forecast horizon. The evidence supports a workload-dependent trade-off and motivates testing longer, readiness-aware lead times. [Project study](../EXPERIMENT_RESULTS.md)

## 3. Introduction

Microservice capacity often changes through horizontal replication. An additional replica can absorb work only after it becomes Ready and joins service routing. Kubernetes HPA responds to measured resource demand [K8S]. Application-level forecasting provides a different input to the scaling decision. This project measures the contribution of that input alongside the operational cost of provisioning replicas.

## 4. Problem statement

Given a measured request-rate history and a qualified per-replica capacity, determine whether a bounded predictive policy improves service performance or reduces replica use under controlled workloads. Compare it against both one fixed replica and a CPU HPA. Track the time of the scale request separately from the time Kubernetes can route traffic to the added replica.

## 5. Motivation

A threshold crossing can occur faster than metric collection, controller reconciliation and readiness. Forecasts can offer lead time when a workload supplies predictable changes. The same forecasts can overestimate peaks or stay high into troughs. An explicit observed-rate guard protects against underestimated demand. The research question is therefore about outcomes of the full control loop, including the guard, rather than forecast error alone.

## 6. Objectives

1. Preserve the PostgreSQL-backed business API and create a database-independent measurement route.
2. Train and version a compact forecasting model with independent holdout data and simple baselines.
3. Implement mutually exclusive fixed, reactive and predictive operating modes with a shared Service.
4. Measure demand, latency, resource use, replica allocation and readiness in matched trials.
5. Provide audited container receipts, a read-only dashboard and a reproducible academic demonstration.

## 7. Literature review and related work

Herbst, Kounev and Reussner define elasticity around adapting resources to demand over time [ELASTICITY]. This motivates measuring the duration and timing of allocated resources rather than counting scale requests alone. Dean and Barroso discuss the effect of response-time tails on interactive systems [TAIL]. That motivates reporting P95 and P99 alongside average latency and counting requests that cross the trial threshold.

Hyndman and Athanasopoulos describe simple forecasting benchmarks such as carrying forward the most recent observation, and emphasize evaluating forecast errors on data excluded from fitting [FPP]. This project compares the fitted model with last-observation persistence and a recent moving average in offline evaluation. The operational baseline is the Kubernetes HPA, which computes replica changes from observed metrics relative to a target and applies stabilization rules [K8S]. Prometheus documents counter-to-rate conversion and handling counter resets, which underpin the telemetry design [PROM]. These works motivate the design. The project measurements and comparative conclusions come from the archived study.

## 8. Existing versus proposed approach

| Mode | Input | Replica ownership | Role in study |
| --- | --- | --- | --- |
| FIXED | Operator selects one replica | No automatic scale writer | Establish whether scaling is needed on the tested traffic |
| REACTIVE | Metrics Server CPU relative to pod requests | Kubernetes HPA | Compare with a standard feedback policy |
| PREDICTIVE | Qualified capacity, observed RPS and 30-second forecast | Python controller via the Deployment scale subresource | Evaluate forecast-aware decisions under the same environment |

## 9. System requirements

The demo uses a dedicated single-node Kubernetes environment and an internal Service. Linux amd64 and a ready Metrics API are required for the recorded portable setup. The Order Service has a 50m CPU request and 200m limit, 128 MiB memory request and 256 MiB limit, and an allowed range of one to two replicas. Java uses 32/96 MiB initial/maximum heap, Serial GC, and one active processor. Tomcat has ten maximum threads and two spare threads. Retain the full database profile and keep the demo database-independent. [Resource budget](../RESOURCE_BUDGET.md) · [Deployment guide](../DEPLOYMENT_GUIDE.md)

## 10. Architecture and design

The Kubernetes Service distributes k6 requests to Ready Order Service pods. Actuator exposes Micrometer metrics. Prometheus discovers pod targets, collects request counters and latency histograms, and provides inputs to the predictor. The Python process includes the scaling controller and serves the native HTML dashboard. Grafana provides optional technical visualization. Metrics Server supplies CPU to HPA. PostgreSQL supports business operations in the full Spring profile. [System architecture](diagrams/01-system.mmd) · [Request and metrics flow](diagrams/02-request-metrics.mmd) · [Deployment](diagrams/06-deployment.mmd)

## 11. Technology stack

Spring Boot and Java provide the HTTP service and Actuator. PostgreSQL persists orders in the normal profile. k6 generates controlled traffic. Prometheus and Metrics Server supply separate metrics paths. Python serves predictions using exported model coefficients and its standard library. Kubernetes runs the workloads, with disposable hosted Kind for verification and K3s for the intended local demo. The release images are prebuilt and digest-checked. Their newer software and measurements are archived separately from the historical experiment. [Architecture](../ARCHITECTURE.md) · [Image handoff](../CONTAINER_IMAGES.md)

## 12. Dataset collection and preprocessing

The validated hello dataset contains independent batches with constant, ramp-up, spike and periodic traces. Collection preserves time, offered load, observed request rate and supporting measurements. The features use observed RPS only. The future label comes from the k6 offered schedule. The observed history uses six consecutive readings on a five-second grid within a single run. The last independent batch was reserved for testing before the feature scaler and regression were fitted. Batch one supplied 100 training examples and batch two supplied 100 test examples. [Versioned dataset](../../experiments/datasets/hello/v1/) · [Training record](../HELLO_LINEAR_FORECAST.md)

## 13. Machine-learning model methodology

Each feature row contains current RPS, lags of one and three samples, the six-reading mean, and the window trend. The trend is the difference between newest and oldest rates divided by 25 seconds. A train-only scaler applies the fitted mean and scale to each feature. The fitted linear score is the intercept plus the weighted sum of standardized features. Runtime inference clips negative estimates to zero. The target is offered demand 30 seconds ahead. A separate forecast evaluation also pairs estimates with observed throughput at the target timestamp. [ML pipeline](diagrams/03-ml-pipeline.mmd) · [Model JSON](../../experiments/results/hello-linear-20261211T111143Z/model.json)

| Held-out model | MAE, RPS | RMSE, RPS | Pooled R² |
| --- | ---: | ---: | ---: |
| Persistence | 12.439 | 20.617 | -0.768 |
| Moving average | 11.200 | 17.619 | -0.292 |
| Linear regression | 11.533 | 15.000 | 0.064 |

The fitted model reduced held-out RMSE. Moving average had lower MAE and the fitted model's R² was weak. The test comprised a single independent batch. [Offline metrics](../../experiments/results/hello-linear-20261211T111143Z/metrics.json)

## 14. Prediction-service implementation

The prediction service validates model schema, feature order and sampling interval. It polls Prometheus on the sampling grid, warms up until the required consecutive samples arrive and publishes the forecast with its target timestamp and freshness. Missing or stale data is marked unavailable. Inference and state reporting are separated from scale authorization. The native dashboard displays current and forecast RPS, freshness, mode, replica state and recent decisions. It places forecast points at target time, and removes stale numeric values during disconnect. [Predictor implementation](../../ml/prediction_service.py)

## 15. Kubernetes autoscaling implementation

The controller compares the larger of observed RPS and forecast RPS with effective qualified capacity. The observed value supplies the current-rate guard when it dominates. If a forecast is absent and observed telemetry is sufficiently valid, the controller can use the documented current-rate fallback. It checks readiness, freshness and policy ownership, and uses hysteresis, low-load confirmation and cooldown before scaling down. The mode switch serializes transitions, revokes the old writer and grants predictive write permission only after validating a matching capacity receipt. The namespaced Role permits updating only Order Service's scale subresource. The studied HPA uses a 50% CPU target relative to the 50m request and scales between one and two. [Decision flow](diagrams/04-decision.mmd) · [Mode ownership](diagrams/05-ownership.mmd) · [Controller source](../../ml/autoscaling.py)

## 16. Experimental methodology

The hosted study used two runner blocks per workload and ran all three modes in every block. The mode order rotated. Each trial began with one Ready replica and fresh telemetry. The workload, application images, resource settings, endpoint, connection reuse and arrival schedule were held constant within the comparison. Each included cluster requalified 70 RPS. Dynamic profiles peaked at 140 RPS. A 100-second low-rate warm-up preceded scoring and a 110-second cooldown followed scoring. Replica-seconds integrate sampled configured replicas across scoring and recovery. k6 reported client-observed HTTP latency and counted failures and drops separately. A failed completion or completed request above 250 ms counted once as a violation. [Experimental workflow](diagrams/07-evaluation.mmd) · [Test plan](../TEST_PLAN.md)

## 17. Results and evaluation

The eight matched blocks produced 24 trials and 225,750 scored requests, with zero failed requests and zero dropped starts. Fourteen individual requests crossed 250 ms, distributed as zero fixed, ten reactive and four predictive. The study had no five-second window whose P95 exceeded that threshold. The separate 253,409 count includes warm-up and cooldown. Interpret the network and endpoint conditions from the same study receipt. [Per-trial data](../../experiments/evaluation/20261212T094046Z-48958992647/trial-summary.csv)

| Live target | Scored pairs | Linear MAE / RMSE, RPS | Persistence MAE / RMSE, RPS |
| --- | ---: | ---: | ---: |
| Observed throughput, pooled | 542 | 41.05 / 54.69 | 41.42 / 65.16 |
| Scheduled offered demand, pooled | 567 | 43.45 / 57.16 | 48.67 / 72.19 |
| Observed throughput, ramp-up | 135 | 57.08 / 64.42 | 24.58 / 29.64 |
| Scheduled offered demand, ramp-up | 137 | 61.74 / 68.67 | 29.42 / 34.55 |

Linear regression improved pooled RMSE on the same target pairs. Ramp-up error was materially worse than persistence for both references. Observed-target coverage was 542 of 768 possible slots, or 70.6%. Forecast availability can vary around scaling and warm-up. The pooled metric measures error magnitude on retained pairs and does not establish advance threshold detection. [Live evaluation](../research/LIVE_MODEL_EVALUATION.md)

## 18. Fixed versus reactive versus predictive comparison

| Workload | Fixed P95, ms | Reactive P95, ms | Predictive P95, ms |
| --- | ---: | ---: | ---: |
| Constant | 1.33 | 1.69 | 1.36 |
| Ramp-up | 31.29 | 21.61 | 46.16 |
| Spike | 63.59 | 77.66 | 62.34 |
| Periodic | 32.37 | 49.22 | 44.91 |

Each cell is the midpoint of two trial P95 values. Predictive had lower P95 than reactive in six of the eight matched blocks, and lower P95 than fixed in two. Predictive used 23% fewer configured replica-seconds than reactive in aggregate, while mean measured CPU was higher on each dynamic profile. Fixed served the tested traffic with no SLA violations. Replica-seconds measure configured replica occupancy. CPU mCPU and memory working-set MiB measure runtime resources separately. [Matched differences](../../experiments/evaluation/20261212T094046Z-48958992647/paired-differences.csv)

![Figure 1. Recorded k6 latency comparison by workload and mode. Values summarize the matched study, with the 250 ms study threshold shown in its protocol.](../../experiments/evaluation/20261212T094046Z-48958992647/latency.png)

Every first dynamic predictive scale-up followed the current-rate guard. Added study pods took 40–57 seconds from creation to Ready. In both spike trials the new replica became Ready after the peak plateau. Reactive requested a second replica during warm-up. The 30-second forecast horizon was shorter than study pod readiness, which limits the possible operational lead. [Replica trace](../../experiments/evaluation/20261212T094046Z-48958992647/replicas.png) · [Readiness data](../../experiments/evaluation/20261212T094046Z-48958992647/pod-readiness.csv)

**Separate hosted rehearsal evidence.** Step 21 ran a 30-minute soak using hardened images and recorded 61,649 requests, zero failures or drops, and 21.44 ms P95. Added pods became Ready after 58–61 seconds. Step 22 loaded that exact bundle and ran a separate guided demonstration with actual replica transitions and interruption recovery. Those receipts describe hosted Kubernetes. The replacement laptop remains unverified. [Step 21](../STEP_21_VALIDATION.md) · [Step 22](../15_MINUTE_DEMO.md#hosted-step-22-rehearsal-evidence)

## 19. Security and operational considerations

The demo uses an internal Service, loopback forwarding and an isolated namespace. Image configuration IDs and archive SHA256 are recorded. The controller never receives cluster-admin or a Docker socket and may update only the named scale subresource in predictive mode. The reviewed Spring MVC issues were addressed by the Step 20 upgrade. Step 21's archived scan reported zero findings in the two hardened application images at that scan date. Supporting images, ongoing disclosure and broader production controls remain separate security concerns. Keep Secrets scoped and keep the optional Grafana endpoint private. [Audit](../FINAL_AUDIT_REPORT.md) · [Step 21 scan](../../experiments/audits/20261213T074404Z-step21/security/security-summary.json)

## 20. Limitations and threats to validity

**Internal validity.** Shared hosted runners can vary in CPU scheduling and contention. Observations are sampled, and connection reuse can bind existing connections to a subset of pods. HPA scaled during warm-up, which affects its measured replica occupancy.

**Construct validity.** The training target is offered traffic, whereas live observed throughput can lag or mask demand. Replica-seconds approximate configured occupancy and do not measure CPU time or cost. A 250 ms test criterion applies to the experiment. No general application SLA follows.

**External validity.** Only two matched blocks per workload, one endpoint and a small bounded cluster were studied. Results do not establish business-API performance over PostgreSQL, multi-node behavior, or the replacement laptop's capacity.

**Statistical validity.** The repeated samples are correlated, forecast coverage is incomplete and there are few tail violations. The evidence supports descriptive comparisons within the matched blocks.

## 21. Future enhancements

Evaluate a longer forecast horizon against measured provisioning lead, with a pre-specified scoring protocol. Expand independent runs, vary spike timing and include richer workload signals such as queue depth or offered traffic. Compare time-to-ready distributions and tail latency by workload with additional repetitions. Test a business workload and a multi-node deployment as separate experiments. Continue scanning supporting images and qualify the exact bundle on the presentation laptop.

## 22. Conclusion

The project demonstrates a bounded forecast-aware control loop, verified mode ownership and portable hosted deployment. The matched study identified a reduction in configured replica occupancy relative to reactive HPA, alongside workload-dependent latency and higher measured dynamic CPU usage. The initial scale-ups depended on observed demand. Future work should measure whether longer lead times and additional demand signals improve threshold timing under the same experimental controls.

## 23. References

- **[ELASTICITY]** N. R. Herbst, S. Kounev, and R. Reussner, “Elasticity in Cloud Computing: What It Is, and What It Is Not,” *10th International Conference on Autonomic Computing (ICAC)*, USENIX, 2013. [Proceedings record](https://www.usenix.org/conference/icac13/technical-sessions/presentation/herbst)
- **[TAIL]** J. Dean and L. A. Barroso, “The Tail at Scale,” *Communications of the ACM*, vol. 56, no. 2, pp. 74–80, 2013. [DOI 10.1145/2408776.2408794](https://doi.org/10.1145/2408776.2408794)
- **[FPP]** R. J. Hyndman and G. Athanasopoulos, *Forecasting: Principles and Practice*, 3rd ed., OTexts, 2021. [Simple forecasting methods](https://otexts.com/fpp3/simple-methods.html) · [Forecast accuracy](https://otexts.com/fpp3/accuracy.html)
- **[K8S]** Kubernetes Documentation, “Horizontal Pod Autoscaling.” [Algorithm and behavior](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)
- **[PROM]** Prometheus Documentation, “Query functions.” [Rate and histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- **Project primary sources.** [Matched evaluation](../EXPERIMENT_RESULTS.md) · [Model evaluation](../research/LIVE_MODEL_EVALUATION.md) · [Archived claim inventory](EVIDENCE_TO_CLAIM.md)

## 24. Appendices and reproducibility commands

### A. Validate the prebuilt archive and inspect the hosted study

```bash
sha256sum -c lightweight-images.sha256
# From the pinned repository checkout, inspect the historical trial summary.
head -n 5 experiments/evaluation/20261212T094046Z-48958992647/trial-summary.csv
python3 -S -m ml.forecast_runtime \
  experiments/results/hello-linear-20261211T111143Z/model.json 14 15 15 16 17 17
```

### B. Rehearse on the qualified isolated node

```bash
scripts/setup.sh
scripts/start.sh
scripts/present.sh check
mkdir -p rehearsal
receipt="rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-qualification"
scripts/demo.sh qualify "$receipt" 70
scripts/present.sh run "$receipt"
scripts/stop.sh
```

Follow the [reproducibility handoff](REPRODUCIBILITY.md) for fresh setup, image loading, preflight, cleanup, offline evidence and distinct research provenance.
