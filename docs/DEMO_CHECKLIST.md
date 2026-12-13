# Demo checklist

## Before presentation day

- Use the [fresh-laptop quick start](QUICK_START.md) on the replacement laptop. Verify WSL2 or Ubuntu, K3s, node health, available RAM and disk, and packaged Metrics Server. Keep the project isolated.
- Save the verified Step 21 archive and digest receipt offline while the artifact is available. Import the two verified application images and stage the supporting images on the actual node. Check offline with connectivity disabled before relying on it. Keep the [recorded fallback](15_MINUTE_DEMO.md#recorded-fallback) separately available.
- Run the 30-minute laptop stability gate and time the complete 15-minute walkthrough. Keep the receipt whose node UID and image match the deployment. Hosted receipts only demonstrate their own runners.
- Save the live dashboard URL, port-forward command, and the exact qualification directory. Let both application pods and Prometheus settle before the timed session.

## Before starting the timer

- Verify current context and namespace, image and model identities, Hello World, Prometheus, Metrics Server, forecast availability and one Ready replica in FIXED with `scripts/present.sh check`.
- Leave the dashboard forward listening only on loopback. Check its terminal, browser and both forecast and current RPS fields. Open Grafana only if the local rehearsal used it successfully.
- Put the live dashboard and the recorded fallback in separate tabs. If fallback is needed, announce that it is a recording before showing it.

## After the session

- Verify `scripts/stop.sh` restored one Ready replica in FIXED and stopped generated load. Inspect and keep the timestamped presentation folder.
- Optionally confirm scoped removal with `scripts/cleanup.sh "$DEMO_CONTEXT:predictive-autoscaling"`. Keep the namespace, unrelated objects and persistent data.
- Close port-forwards with Ctrl+C. Leave the host and unrelated services untouched.
