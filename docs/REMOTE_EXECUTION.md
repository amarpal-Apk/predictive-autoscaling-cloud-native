# Remote execution

Use GitHub-hosted Ubuntu runners for clean integration tests and controlled experiments. Codex Cloud can run Maven and Python and build Docker images. Its current rootless Docker lacks cgroup enforcement, so use hosted Linux for Kind and tests that require enforced pod limits.

## CI and images

Use the active [Lightweight Kubernetes workflow](../.github/workflows/lightweight-kubernetes.yml) to build and test the deployable Linux images. Select **Run workflow** on the intended ref. After the regression job passes, download its `lightweight-images-<run>-<attempt>` artifact and check `lightweight-images.sha256` if present. Use the [K3s import steps](DEMO_GUIDE.md). Record the workflow run and source revision. Keep a local copy if the demo is scheduled past artifact expiry. Run the workflow again on the exact ref when a fresh archive is needed.

The historical [Remote CI workflow](../.github/workflows/remote-ci.yml) is manually disabled in GitHub. Its GHCR publish job is currently unavailable. The active artifact workflow is the supported distribution path.

## Workload collection and training

Once the [manual research workflow](../.github/workflows/remote-research.yml) is available on the default branch, open **Actions → Remote workload and ML → Run workflow**. Choose a reviewed ref and one of the following modes:

- **collect** starts temporary Compose and Prometheus, runs the existing 90-second k6 ramp-up, and reuses the legacy five-second collector with output redirected to runner storage. It records actual k6 status, logs, summary, UTC timing and a CSV. Missing measurements remain blank. This uses the existing `/api/test` profile and historical instrumentation.
- **train** fits and evaluates the repository's forecast code on archived inputs copied to a temporary location. On current main it uses the validated ten-minute experiment and its persistence, moving-average and ridge comparison. Refs containing the later workload trainer use its pinned requirements and produce the model, metrics, predictions and plot. Training on a fresh trace requires independent validation and a suitable split.

Download the `research-<task>-<run>-<attempt>` artifact from the individual workflow run. Uploads run after failures as well, so check the workflow conclusion and actual command logs before interpreting files. No historical CSV or report is replaced.
