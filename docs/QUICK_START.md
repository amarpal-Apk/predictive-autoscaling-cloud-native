# Portable demo quick start

Use a dedicated Ubuntu Linux or WSL2 Ubuntu environment with single-node K3s. For Ubuntu WSL2, keep the checkout on the Linux filesystem. Choose a higher-memory laptop and follow the [environment setup](DEPLOYMENT_GUIDE.md) before importing images. The portable scripts call the existing demo implementation, including its capacity gate.

From Ubuntu, after K3s and its private kubeconfig are ready:

```bash
git clone --branch fix/final-audit-closure https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native.git
cd predictive-autoscaling-cloud-native
export KUBECONFIG="$HOME/.kube/k3s-demo.yaml"
kubectl config get-contexts
export DEMO_CONTEXT=default # Replace with the dedicated current context's exact name.
export DEMO_RUNTIME=k3s
scripts/setup.sh
```

Import the verified bundle using the [Step 20 remediation bundle handoff](CONTAINER_IMAGES.md#step-20-spring-mvc-remediation-bundle). Use an absolute path to its receipt:

```bash
export DEMO_IMAGE_RECEIPT="$HOME/demo-images/49080878721-1/lightweight-images.ids"
scripts/start.sh                          # add --grafana to enable Grafana
scripts/status.sh
scripts/demo.sh html                       # keep running in a separate terminal
```

Open `http://localhost:8090/dashboard`. Use `scripts/demo.sh grafana` in another terminal for optional Grafana at `http://localhost:3000`.

```bash
mkdir -p rehearsal
scripts/demo.sh run "rehearsal/$(date -u +%Y%m%dT%H%M%SZ)-portable" 70
scripts/stop.sh
scripts/cleanup.sh "$DEMO_CONTEXT:predictive-autoscaling" # optional confirmed removal
```

The five-minute run qualifies capacity, switches to PREDICTIVE with its receipt, runs controlled load, records evidence and attempts to restore FIXED on exit. Verify the observed transitions and load results in the run directory. Follow the [demo guide](DEMO_GUIDE.md) for the 30-minute local stability gate and the timed rehearsal.
