# Predictive Order Service autoscaling

The existing Python prediction application owns Order Service scaling in predictive mode. Its base Kubernetes deployment is an observer in dry-run mode. Compose leaves the controller off. The controller samples the existing five-second prediction feed and evaluates every ten seconds. The existing model forecasts 30 seconds ahead.

## Capacity and decisions

The conservative historical calibration is **70 RPS per replica** on hosted Kind. That rate passed its own 60-second trial after a separate 100 RPS confirmation and already includes the 30% calibration reserve. The controller defaults to zero additional headroom. An explicit `SCALING_EXTRA_HEADROOM` reduces the measured safe rate once more, for example 10% extra gives a target of 63 RPS with a verified 70 RPS baseline. The optional margin is a policy input and should be recorded with each comparison. [Capacity calibration](CAPACITY_CALIBRATION.md)

The desired count is the ceiling of workload divided by effective capacity, bounded to 1–2. At these bounds, demand above the one-replica target calls for two replicas. The workload signal is the larger of forecast and current delivered RPS. That guard can respond to an observed overload that the model underpredicts. When a prediction is unavailable the controller can use a fresh current rate. Scale-down requires demand at or below 85% of the one-replica target for two distinct evaluations. The default cooldowns are 30 seconds for an increase and 60 seconds for a decrease. An attempted write, including a timeout, starts cooldown. Startup waits the longer cooldown so a controller restart cannot immediately repeat a write.

The controller holds during a Deployment rollout or when ready, actual, and configured counts differ. It also holds when Prometheus is missing, stale, or has a different healthy target count from Kubernetes. It refuses to act when an HPA targets the Deployment or when it cannot check HPA ownership. The scale write includes the previously read Kubernetes resource version so a concurrent Deployment change causes the request to fail. The next evaluation reads Kubernetes again.

## Qualify a runtime and enable writes

Use the hardware, image, profile and supporting stack intended for the run. Keep the controller in dry-run and remove any HPA from the Order Service before calibrating. Keep one ready replica and confirm the 200m CPU quota, 256 MiB memory limit, JVM flags and Tomcat settings. Use the original [calibration protocol](CAPACITY_CALIBRATION.md) for increasing stages, confirmation and a separate headroom trial. On WSL2/K3s start at 5 RPS and increase cautiously with Compose and Docker Desktop Kubernetes stopped. Use the final ClusterIP Service and the in-cluster load Job. To change a stage, adjust the Job's `OFFERED_RPS`, `DURATION`, `P95_MS` and `MIN_REQUESTS` in a temporary copy of `infrastructure/kubernetes/lightweight/load.yaml`, then delete that Job before the next stage.

For each run record the UTC run ID, host and Kubernetes version, deployed image ID, limits, offered and delivered requests, p95, failed checks, dropped iterations, restarts and cgroup pressure. A calibration stage must deliver at least 99% of the offered traffic, with p95 at or below 50 ms, at most 1% failed requests and checks, zero drops and no restarts. Confirm that the load generator itself has headroom. Follow the separate 70% headroom trial in the calibration protocol to derive a safe local rate. A hosted result does not qualify a different local node.

With a passing local receipt, replace the placeholders below with its measured safe RPS and evidence identifier. A request for live mode with an empty `CAPACITY_EVIDENCE` stays in dry-run. Treat this field as the operator's attestation for the deployed runtime. Leave the base settings in dry-run if the evidence does not apply.

```bash
dir=infrastructure/kubernetes/lightweight
ns=predictive-autoscaling
kubectl -n "$ns" delete hpa order-service --ignore-not-found
kubectl -n "$ns" get hpa
kubectl apply -f "$dir/optional/predictive-write.yaml"
kubectl -n "$ns" set env deploy/prediction-service \
  SCALING_MODE=live SAFE_CAPACITY_RPS='<measured safe RPS>' CAPACITY_EVIDENCE='<run ID>'
kubectl -n "$ns" rollout status deploy/prediction-service
```

Check for an HPA with a different name that targets `order-service`. Complete each mode transition before starting another. Avoid manual replica edits or reapplying the Order Service Deployment during a predictive trial. To return to fixed or reactive control, revoke the writer RoleBinding first, remove the controller environment overrides, and wait for the predictor rollout. Then set a fixed replica count or apply the optional HPA.

```bash
kubectl -n "$ns" delete rolebinding prediction-service-writer --ignore-not-found
kubectl -n "$ns" set env deploy/prediction-service \
  SCALING_MODE- SAFE_CAPACITY_RPS- CAPACITY_EVIDENCE- SCALING_EXTRA_HEADROOM-
kubectl -n "$ns" rollout status deploy/prediction-service
kubectl apply -f "$dir/optional/hpa.yaml"
```

The read Role can fetch the Order Service Deployment and scale and list HPAs in the project namespace. The optional writer can update only the named Order Service scale subresource. The predictor runs as one replica with a Recreate deployment strategy. The HTTP endpoints expose state for reading.

## Observe and verify

Forward the existing prediction Service on loopback and open `http://localhost:8090/dashboard`. The same application exposes `/scaling` JSON and `order_autoscaling_*` metrics. Status includes current, ready and desired replicas, current and predicted RPS, mode, reason, event counters and the latest 30 events. The event history and counters are in memory and restart with the predictor.

```bash
kubectl -n predictive-autoscaling port-forward svc/prediction-service 8090:8090
```

The hosted Lightweight Kubernetes check reruns the measured 70 RPS rate against the final one-replica stack before enabling writes in the temporary cluster. It tests a real permission failure, a live traffic-driven scale-up and scale-down, readiness timing, loss of Prometheus and HPA ownership. A separate forecast replay supplies a known input to the controller and exercises the real scale API. Unit tests verify hysteresis, cooldown, fallback, stale data and replica bounds. Inspect the run's UTC-qualified artifacts for events and actual exit codes. Compare measured readiness with the model horizon before relying on predictive lead time, especially for cold starts on the laptop.
