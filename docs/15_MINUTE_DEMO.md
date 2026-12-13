# 15-minute academic demonstration

Use the [checklist](DEMO_CHECKLIST.md) before the timer starts. The [quick start](QUICK_START.md) is the fresh-laptop setup. Keep the dashboard and a terminal visible. Use the same authorized kubeconfig and environment variables in each terminal.

## Prepare before the timer

```bash
scripts/setup.sh
scripts/start.sh                # add --grafana only if it passed local rehearsal
scripts/demo.sh html            # run in a separate terminal
```

Open `http://127.0.0.1:8090/dashboard`. Optionally run `scripts/demo.sh grafana` in another terminal and open `http://127.0.0.1:3000`.

```bash
mkdir -p rehearsal
receipt="rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-qualification"
scripts/demo.sh qualify "$receipt" 70
scripts/present.sh check
```

Save the actual receipt path for the presentation terminal. If 70 RPS fails, investigate and run the existing qualification at 60 RPS in a new directory. A forecast may need six consecutive five-second samples. Start the presentation only after `check` shows healthy, fresh metrics and a forecast. Zero RPS is a valid observation. An empty value is unavailable data. Allow time for K3s, first image use, pod readiness and Prometheus warm-up outside the presentation.

## Timed sequence

| Time | Operator action | Explain to the teacher |
| --- | --- | --- |
| 0:00–2:00 | Show architecture and `kubectl -n predictive-autoscaling get deploy,pods`. | Requests enter one Service. Prometheus feeds the predictor and the controller has a separate scaling decision. The Order Service requests 50m CPU and 128 MiB memory with 200m and 256 MiB limits. It can run one or two replicas. |
| 2:00–4:00 | Run the Hello World command below. Show the dashboard and the telemetry from `scripts/present.sh check`. | Point to actual RPS, forecast RPS, target timestamp, freshness, and current policy. The horizon is 30 seconds. A forecast is telemetry and does not itself authorize a write. |
| 4:00–5:00 | Show FIXED. Optionally run `scripts/demo.sh reactive`, `kubectl -n predictive-autoscaling get hpa order-service`, then `scripts/stop.sh`. | FIXED uses one replica. REACTIVE lets HPA respond to CPU. PREDICTIVE gives the Python controller exclusive scale-write authority. Use the recorded HPA result if there is too little time for inspection. |
| 5:00–11:00 | Run `scripts/present.sh run "$receipt"` and observe the dashboard. | The script validates the already-prepared node/image receipt. Its five-minute pattern ramps to twice verified capacity, then falls to 5 RPS. A new pod can take **58–61 seconds** to become Ready in hosted evidence. Configured and Ready replicas can differ during this window. |
| 11:00–13:00 | Move to the comparison at 11:00. If the live cycle is incomplete, interrupt and use the recorded evidence. | The matched study reported 23% fewer configured replica-seconds than reactive HPA and more measured CPU on the dynamic profiles. Discuss latency and readiness separately. |
| 13:00–15:00 | Check FIXED and explain the confirmed cleanup. Use the commands below. | Point to one Ready replica, absence of HPA and load Job, and the saved evidence. Close the forwards. |

```bash
ns=predictive-autoscaling
kubectl -n "$ns" get --raw "/api/v1/namespaces/$ns/services/order-service:8080/proxy/api/hello"
# Expected body: Hello World!

scripts/stop.sh
kubectl -n "$ns" get deploy/order-service
kubectl -n "$ns" get hpa,job
# Expected: 1/1 Ready, no demo load Job and no HPA.
scripts/cleanup.sh "$DEMO_CONTEXT:$ns"  # Optional, after showing the final FIXED state
```

The guided command saves the real context, image and model receipts, timestamped live status, scaling decisions, events, k6 logs and an exit status under `rehearsal/*-present-*`. A successful run requires an observed Ready sequence of one, then two, then one. Ctrl+C or TERM stops generated load and attempts to restore FIXED. Inspect `recovery.log` and rerun `scripts/stop.sh` if the cluster was unreachable.

## What the evidence supports

The earlier study and the hosted rehearsals used the **current-rate guard** for the initial live scale-ups. Forecast-driven scale-down uses the expected low demand and other safety checks. Read the applied reason from the actual event before describing it. Anticipatory scale-up has not been demonstrated. Configured replica-seconds are the area under the configured replica-count curve. CPU and memory are separate resource measurements. A scripted load establishes demonstration behavior on its tested environment. The matched trials support the research comparison. [Experimental results](EXPERIMENT_RESULTS.md)

## Recorded fallback

Before the session, copy this guide, the [Step 21 review](../experiments/audits/20261213T074404Z-step21/stability/review.json), its [rates](../experiments/audits/20261213T074404Z-step21/stability/rates.csv), the [reactive events](../experiments/audits/20261213T074404Z-step21/reactive/reactive-hpa-events.json), and the [matched-run plots](../experiments/evaluation/20261212T094046Z-48958992647/) to the presentation machine. Keep the repository-relative paths or open the files directly. Start the fallback with the visible label **Recorded hosted Kind results — not live**. Show the Step 21 Ready sequence, latency and forecast data, then show the matched research plots separately. Use it if images, networking, forecast freshness, scaling, or the browser fail during the timed slot.

## Hosted Step 22 rehearsal evidence

[Run 49100149747](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49100149747) passed the guided presentation and browser jobs in fresh Kind using the exact [Step 21 bundle](CONTAINER_IMAGES.md#step-21-hardened-bundle). The live run used a 60 RPS qualification receipt, issued 14,149 requests in 299.80 seconds with zero HTTP failures and zero dropped iterations, and measured 39.92 ms P95. It observed Ready replicas 1→2→1. The controller recorded a current-rate-guard scale-up and a forecast scale-down. A separate TERM during active load yielded exit 143, removed the generated Job, restored FIXED and verified one Ready replica. The tests also rejected the wrong context, image and receipt, and handled an occupied forwarding port and unavailable Prometheus and Metrics Server. Cleanup preserved an unrelated ConfigMap.

The browser run passed desktop and 390 px mobile checks, the 30-second forecast target, Ready-state transitions, disconnect and recovery. Grafana recorded 117 successful query batches with zero browser errors. [Guided artifact](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49100149747/artifacts/16671166448) · [Browser artifact](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49100149747/artifacts/16670422359) · [Archived receipts](../experiments/rehearsals/20261213T104730Z-step22/)

The fallback files were opened and checked from the local checkout. GitHub artifact expiration, whole-machine offline operation, Windows networking and the timed teacher walkthrough were not exercised on a physical laptop.
