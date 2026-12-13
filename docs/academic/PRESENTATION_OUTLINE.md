# Faculty presentation outline

Fourteen slides, 15 minutes total. The deck uses a short live excerpt. Use the separate [15-minute operator sequence](../15_MINUTE_DEMO.md) when the entire slot is reserved for a live run. Prequalify any live node before presenting.

## 01. Predictive Autoscaling for Microservices Using Machine Learning

**Time:** 0:00–0:25

- M.Tech final-year project
- Student ID 2022wb15543
- Supervisor Sharan Patil | Wipro Technologies, WASE

**Visual:** Title layout.

**Presenter notes:** State the research question in one sentence. This study measures the complete scaling loop under four workloads.

## 02. Why readiness changes the problem

**Time:** 0:25–1:10

- CPU HPA reacts to measured utilization
- A new pod helps after it becomes Ready
- Forecasts can offer lead time when demand has usable patterns

**Visual:** [Decision flow](diagrams/04-decision.mmd)

**Presenter notes:** Distinguish a scale request from actually serving traffic. Explain the motivation for a forecast and the need for a current-rate guard.

## 03. Objectives and comparison

**Time:** 1:10–1:50

- Fixed one-replica baseline
- CPU-reactive Kubernetes HPA
- Forecast-aware Python controller
- Compare latency, replicas and measured resources

**Visual:** [Policy ownership](diagrams/05-ownership.mmd)

**Presenter notes:** The fixed baseline tells us whether extra replicas were needed. All policies share the same application and Service.

## 04. System architecture

**Time:** 1:50–2:45

- Spring Boot Order Service and Kubernetes Service
- Actuator metrics scraped by Prometheus
- Python predictor, native dashboard and optional Grafana
- PostgreSQL retained in the full profile

**Visual:** [System architecture](diagrams/01-system.mmd)

**Presenter notes:** Follow k6 traffic to a Ready pod and trace the metric path. The scored Hello World profile avoids the database dependency. Full profile functionality is verified separately.

## 05. Workloads and independent batches

**Time:** 2:45–3:45

- Constant, ramp-up, spike and periodic k6 traffic
- Features come from measured request rates
- Labels come from scheduled offered demand
- Hold out one complete batch before fitting

**Visual:** [Training and inference pipeline](diagrams/03-ml-pipeline.mmd)

**Presenter notes:** Explain why observed throughput and offered demand differ when the application is saturated. Keep windows within one trace.

## 06. Linear regression at the edge

**Time:** 3:45–5:00

- Six observations at five-second intervals
- Current rate, two lags, mean and trend
- 30-second target
- Held-out RMSE 15.00 RPS vs 20.62 for persistence

**Visual:** [Held-out actual versus predicted](../../experiments/results/hello-linear-20261211T111143Z/actual-vs-predicted.png)

**Presenter notes:** Show one prediction trace. Linear regression is compact and transparent. The moving average had better MAE than linear regression, and held-out R² was weak.

## 07. How scaling decisions work

**Time:** 5:00–6:05

- Compare the larger of measured and forecast RPS with capacity
- Check readiness, freshness and cooldown
- Authorize a single writer per mode
- Require a matching capacity receipt for PREDICTIVE

**Visual:** [Controller decision](diagrams/04-decision.mmd)

**Presenter notes:** The receipt is tied to the cluster node UID, running image and demo profile. Discuss why a prediction can be present without a scale action.

## 08. Matched hosted design

**Time:** 6:05–7:00

- Eight independent blocks and 24 trials
- Four traffic patterns, three modes per block
- 70 RPS requalification on every included Kind node
- 225,750 scored requests, zero failures or drops

**Visual:** [Experimental workflow](diagrams/07-evaluation.mmd)

**Presenter notes:** Conditions are matched within a runner block. The study uses a 250 ms request criterion and separates scored results from warm-up and cooldown.

## 09. Latency and the fixed baseline

**Time:** 7:00–8:25

- Predictive P95 lower than reactive in six of eight blocks
- Ramp-up favored reactive over predictive on median P95
- Fixed served the traffic with zero 250 ms violations

**Visual:** [Recorded latency comparison](../../experiments/evaluation/20261212T094046Z-48958992647/latency.png)

**Presenter notes:** Define P95 as the threshold at or below which about 95 percent of measured requests fall. The matched win count and workload medians describe different aggregations.

## 10. Replica occupancy and measured CPU

**Time:** 8:25–9:30

- Predictive used 23% fewer configured replica-seconds than reactive
- Predictive measured higher CPU on dynamic workloads
- Compare working-set memory separately

**Visual:** [Recorded resource comparison](../../experiments/evaluation/20261212T094046Z-48958992647/resources.png)

**Presenter notes:** Replica-seconds are the area under the configured replica-count curve. CPU and memory are independently sampled. The study did not isolate the cause of the CPU difference.

## 11. Forecast quality and scaling lead time

**Time:** 9:30–10:35

- Pooled observed RMSE 54.69 RPS vs 65.16 for persistence
- Ramp-up observed RMSE 64.42 vs 29.64
- First dynamic scale-ups used the current-rate guard
- Study added pods needed 40–57 seconds to become Ready

**Visual:** [Recorded replica transitions](../../experiments/evaluation/20261212T094046Z-48958992647/replicas.png)

**Presenter notes:** The pooled improvement can coexist with a worse workload-specific error. The live forecast horizon was shorter than readiness. The experiment did not demonstrate anticipatory scale-up.

## 12. Scope and limitations

**Time:** 10:35–11:20

- One lightweight HTTP route and a single hosted node
- Two matched blocks per workload
- Available forecast pairs cover 70.6% of observed slots
- Replacement-laptop readiness remains unverified

**Visual:** Text with the three evidence scopes: training, research and rehearsal.

**Presenter notes:** Discuss correlated samples, warm-up effects and shared runners. A hosted test result and a laptop capacity receipt have different scopes.

## 13. Live excerpt and recorded fallback

**Time:** 11:20–13:35

- Show Hello World, dashboard and FIXED state
- Point to current RPS, forecast target and Ready pod count
- Use the recorded 1→2→1 evidence for the complete cycle
- Return to FIXED after any live activity

**Visual:** [Guided demo and recorded fallback](../15_MINUTE_DEMO.md)

**Presenter notes:** Open the verified dashboard only after preflight. A full predictive sequence uses five minutes, which exceeds this excerpt. Put “Recorded hosted Kind results — not live” on screen before showing hosted scaling evidence.

## 14. Conclusion and questions

**Time:** 13:35–15:00

- Forecast-aware scaling reduced replica occupancy in this study
- Latency and resource outcomes depended on workload
- Next test: longer, readiness-aware lead times and independent replication
- Questions

**Visual:** Conclusion layout.

**Presenter notes:** Summarize the guarded control loop and the strongest scope limitation. Be ready to discuss why fixed was competitive and why a longer horizon also needs empirical validation.
