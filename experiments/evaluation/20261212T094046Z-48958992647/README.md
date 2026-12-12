# Hosted matched autoscaling evaluation

These datasets were derived from the measured [GitHub Actions run 48958992647](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647). The results cover only the Order Service's database-independent `/api/hello` endpoint. The source workflow SHA and image IDs are in each block's receipts. Full raw k6 points and Kubernetes telemetry are downloadable from the workflow run. The checked-in k6 JSON summaries cover all traffic phases. The trial-summary CSV and k6-window CSV score the main workload interval as described in the test plan.

| Evidence | Contents |
| --- | --- |
| [Qualification](qualification.csv) | Capacity gate, effective limits, run outcome and artifact ID for each block |
| [Trials](trial-summary.csv) · [Matched differences](paired-differences.csv) | Core workload metrics and predictive-minus-baseline outcomes; replica-seconds also include cooldown |
| [Five-second k6 windows](k6-windows.csv) | Scheduled and completed traffic, P95, failures, drops and SLA violations |
| [Kubernetes telemetry](telemetry.csv) · [Pod timing](pod-readiness.csv) | Replica counts, mode, scaling decisions, measured resource use, startup and readiness |
| [Forecasts](forecasts.csv) | Issued and target times, observed rates, offered rates and persistence baseline |
| [Receipts](receipts/) | k6 JSON summaries, experiment schedules, image receipts and exit statuses |

- [Workload](workload.png) shows observed rates with solid lines, forecasts at their target times with dashed lines, and offered traffic with a dotted line.
- [Replicas](replicas.png) shows configured replicas with solid lines and Ready replicas with dashed lines.
- [Latency](latency.png) shows P95 in each five-second scoring window.
- [Resources](resources.png) shows CPU with solid lines and working-set memory with dashed lines. Gaps identify intervals without complete pod resource telemetry.

[Research evaluation](../../../docs/EXPERIMENT_RESULTS.md) · [Model evaluation](../../../docs/research/LIVE_MODEL_EVALUATION.md) · [Test plan](../../../docs/TEST_PLAN.md)
