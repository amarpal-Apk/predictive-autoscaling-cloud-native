# Viva preparation

## Problem and design

1. **Why predictive autoscaling?** A replica takes time to become Ready. Predictable demand patterns may provide lead time before a feedback policy observes saturation.
2. **What is your main contribution?** A reproducible forecast-aware controller, matched policy comparison and measured explanation of when forecasts affected scaling.
3. **Why include FIXED as a baseline?** It measures whether extra replicas improved the tested traffic. Fixed handled this experiment with zero 250 ms violations.
4. **Why compare with HPA?** HPA is Kubernetes' common reactive baseline. It responds to measured CPU against a configured target.
5. **What does HPA's 50% mean?** Utilization is relative to the requested CPU. With a 50m request, 50% corresponds to about 25m per target pod.
6. **Why use Hello World?** It isolates HTTP serving and scaling from database contention. The separate full-profile integration validates PostgreSQL behavior.
7. **How do the two service profiles differ?** The default profile provisions PostgreSQL-backed business routes. The demo excludes database auto-configuration and database-dependent beans.
8. **What is the request path?** k6 reaches a Kubernetes Service. Endpoints route new requests toward Ready Order Service pods.
9. **Why constrain replicas to one or two?** The bounded setup matches the isolated lightweight experiment and simplifies repeatable policy comparison.

## Forecasting

10. **Why linear regression?** It provides a transparent, small baseline with inexpensive dependency-free inference after exporting parameters.
11. **Why a 30-second horizon?** It is the frozen short-term target for the sampling contract. Results show that it is shorter than pod readiness, so a longer horizon deserves separate testing.
12. **Which features are used?** Current RPS, one- and three-sample lags, the six-sample mean and the change from oldest to newest divided by 25 seconds.
13. **What is the label?** Scheduled offered demand at the future target. Live evaluation also compares with the observed throughput at that time.
14. **What causes offered and observed rates to differ?** Queueing, saturation, telemetry windows, pod startup and incomplete measurements can all separate them.
15. **How did you prevent leakage?** Split by complete batch before fitting. Fit preprocessing and model parameters on training rows only. Keep every feature window within one run.
16. **What are persistence and moving average?** Persistence forecasts the last observed rate. Moving average uses the mean of the six recent rates.
17. **What did offline evaluation find?** Linear regression RMSE was 15.00 RPS, lower than persistence and moving average. Moving average gave the lower MAE.
18. **What did live model evaluation find?** Pooled observed RMSE was 54.69 RPS versus 65.16 for persistence. On ramp-up it was 64.42 versus 29.64, so persistence performed better there.
19. **Why do MAE and RMSE sometimes favor different models?** RMSE squares errors before averaging, so large misses carry more influence than under MAE.
20. **Why does low forecast error not guarantee early scaling?** Averaged error is separate from correctly timing the threshold crossing, and controller delay and pod readiness still apply.

## Control and measurement

21. **How does Prometheus collect metrics?** It scrapes per-pod Actuator endpoints, derives rates from request counters and aggregates route measurements across pod targets.
22. **What does Metrics Server do here?** It supplies CPU observations to HPA. Prometheus feeds request telemetry to the predictor and dashboards.
23. **What is the current-rate guard?** The controller compares capacity with the larger of current and predicted RPS when both are available. A high current rate can drive scale-up even if the forecast is low.
24. **What triggered the initial dynamic scale-ups?** The current-rate guard after demand rose. The study did not demonstrate anticipatory scale-up.
25. **How does scale-down differ?** The controlling load proxy must remain sufficiently low for confirmation and pass cooldown and readiness checks. A forecast can govern the lower-load decision when it dominates current rate.
26. **What is a capacity receipt?** A verification result that binds a qualified RPS threshold to the node UID, running Order Service image and demo profile.
27. **How is a scale write authorized?** A namespace-scoped RoleBinding grants the predictor update access to the named Deployment's scale subresource during PREDICTIVE.
28. **How do you avoid competing writers?** The serialized mode switch removes old write access or HPA before enabling the selected owner.
29. **Why did pods take longer than the horizon?** Container process start and readiness are different events. Initialization, probes and application readiness delayed traffic admission after the process started.
30. **What are P50, P95 and P99?** They are latency cutoffs at or below which roughly 50%, 95% and 99% of the sampled requests finish.
31. **What is a dropped iteration?** A planned k6 workload start that did not occur. It is tracked separately from HTTP failures.
32. **Why did fewer replica-seconds not imply lower CPU?** Replica-seconds integrate replica count. CPU measures consumption. A workload can spend less time at two replicas and still use more CPU during the sampled interval.
33. **How did you match the trials?** Use the same runner block, verified capacity, request schedule, image, resource limits and endpoint across modes. Rotate their run order.

## Validity, recovery and security

34. **What are the main threats to validity?** Hosted runner variance, two blocks per workload, correlated telemetry, incomplete forecast coverage and a single lightweight route.
35. **What would you improve next?** Test readiness-aware lead times, collect independent workload runs and compare with stronger baselines on separate business traffic.
36. **How does the demo recover from interrupted load?** The wrapper stops the generated load, attempts to restore FIXED and records its exit status and recovery log.
37. **Why are image digests and receipts necessary?** They tie measured behavior and scans to exact content. A changed build can change capacity, observability or security.
38. **What can you claim from the image scan?** At the recorded scan date, the two Step 21 application images had zero findings. Other supporting images and future disclosures remain outside that result.
39. **What if the classroom machine cannot reach GitHub?** Use a pre-staged verified image archive and supporting images. Display the checked-in recordings with the explicit hosted-results label if the live environment fails.
40. **Does hosted verification prove the demo laptop is ready?** The replacement laptop must pass its own resource checks, node and image qualification, stability and timed rehearsal.
