# Reactive HPA comparison

The Order Service CPU HPA uses the existing Metrics Server and the Kubernetes resource metrics API. The initial target was **70%** of the frozen **50m CPU request**, or **35m per pod**. At 70 RPS, the one-pod stage generally measured 26–33m before a late 42m sample triggered scale-up. At 5 RPS the settled sample was 6m, with a 26m transient. A diagnostic 100 RPS stage dropped five iterations. The calibrated target is **50%** or **25m per pod**. With Kind's default 10% scale-up tolerance, its effective trigger is above 27.5m, between the observed transient at 5 RPS and the sustained high-load samples. [Initial Kind calibration](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48823399615) The CPU limit stays at 200m. Kubernetes also applies the control plane's utilization tolerance and readiness rules. One sample above 35m alone does not necessarily trigger a scale-up.

The HPA can request one or two replicas. Scale-up has no stabilization delay and can add one pod per 15 seconds. Scale-down uses a 60-second stabilization window and can remove one pod per 60 seconds. This keeps reductions conservative while making the measured recovery practical to compare with the predictive controller's 60-second scale-down cooldown. The two policies use different signals and Kubernetes still applies its own reconciliation cadence.

## Switch modes

Use a kubectl context for the intended cluster with administrative access to this namespace, including impersonation to check the predictor's permissions. The script requires Bash, kubectl and jq. Run it from the repository, after deploying the lightweight stack. It manages HPAs targeting Order Service, even if their object names differ.

```bash
switch_mode=infrastructure/kubernetes/lightweight/switch-mode.sh
bash "$switch_mode" FIXED
bash "$switch_mode" REACTIVE
bash "$switch_mode" PREDICTIVE <measured-safe-rps> <calibration-run-id>
```

Replace the predictive placeholders with the safe capacity and evidence ID for the deployed runtime. See [predictive calibration](PREDICTIVE_AUTOSCALING.md).

| Mode | Replica control | Predictor |
| --- | --- | --- |
| FIXED | One Order Service replica, with any Order Service HPA removed | Forecasts and observes in dry-run with write permission revoked |
| REACTIVE | CPU HPA with a range of 1–2 | Forecasts and observes in dry-run with write permission revoked |
| PREDICTIVE | Python policy with a range of 1–2 and any Order Service HPA removed | Forecasts and writes after qualification and startup cooldown |

The switch takes a namespace-local ConfigMap lock, revokes the predictor's writer binding, verifies the revocation, removes prior Order Service HPAs, and waits for the predictor to enter observer mode. It then enables only the selected writer. The predictor also independently holds scale writes if it sees an Order Service HPA or cannot read the HPA list. The predictor may restart briefly when its configuration changes. The Service, Prometheus and prediction endpoints remain available in each settled mode.

Use the switch script for each transition and avoid manually changing HPA or writer RBAC during a switch. If a process crashes and leaves a lock, confirm there is no running switch before deleting the `order-service-mode-transition` ConfigMap in the project namespace. Rerun the desired mode to reconcile state.

`GET /status` reports `scaling.operating_mode` and Prometheus exposes `order_autoscaling_operating_mode{mode="FIXED|REACTIVE|PREDICTIVE"}` with the active value set to 1. `UNKNOWN` means the cluster state could not be verified or the replica count is outside the fixed baseline while both autoscalers are disabled. `scaling.mode` continues to show the predictive controller's own execution mode, such as `dry-run` in REACTIVE. The dashboard shows both.

## Verify and calibrate

Enable REACTIVE on the target runtime and confirm that `kubectl top pods -n predictive-autoscaling` returns fresh Order Service samples. Check the HPA configuration and evidence through `kubectl describe hpa order-service -n predictive-autoscaling`. Run the same hello workload used for the fixed and predictive comparison. Record offered and delivered RPS, average CPU utilization, HPA events, configured and ready replica counts, latency and failed requests. Measure a quiet stage and a sustained high stage, then lower the load and observe stabilization and recovery. Use the measured separation between quiet and busy CPU utilization to assess the target on each runtime. Keep the frozen CPU request and record any target changes before comparative experiments.

The hosted Kind check records these measurements with five-second polling, verifies an actual scale-up and scale-down, checks the Metrics Server API and the mode labels, and exercises FIXED → REACTIVE → FIXED → PREDICTIVE → REACTIVE → FIXED. It qualifies the predictive handoff after the reactive experiment using the original capacity calibration’s persistent connections. It checks that the predictor lacks scale-write permission in FIXED and REACTIVE. Runtime evidence is archived with the workflow. Local WSL2/K3s needs its own measurements before comparing policies.
