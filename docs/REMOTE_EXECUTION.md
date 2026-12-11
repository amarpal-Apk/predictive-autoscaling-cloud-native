# Remote execution

Use GitHub-hosted Ubuntu runners for clean integration tests and controlled experiments. Codex Cloud can run Maven and Python and build Docker images. Its current rootless Docker lacks cgroup enforcement, so use hosted Linux for Kind and tests that require enforced pod limits.

## CI and images

[Remote CI](../.github/workflows/remote-ci.yml) runs on pull requests and relevant pushes to main. It builds with Java 17 and cached Maven dependencies, runs Java and Python tests, builds a Linux amd64 Docker image, validates the existing Kubernetes manifests against a temporary Kind API server, and exercises PostgreSQL-backed REST and Actuator. The cluster is deleted at job end. Download Surefire reports and any port-forward log from the run's **Artifacts** panel.

To publish, open **Actions → Remote CI → Run workflow**, choose `main` and enable `publish_image`. After verification passes, the publish job pushes `ghcr.io/<owner>/<repo>/order-service:<commit-sha>`. Only that job requests package write access. Private package access, Actions availability, and registry quotas depend on repository settings. The image is for Linux amd64, including an x86-64 WSL2 installation.

## Workload collection and training

Once the [manual research workflow](../.github/workflows/remote-research.yml) is available on the default branch, open **Actions → Remote workload and ML → Run workflow**. Choose a reviewed ref and one of the following modes:

- **collect** starts temporary Compose and Prometheus, runs the existing 90-second k6 ramp-up, and reuses the legacy five-second collector with output redirected to runner storage. It records actual k6 status, logs, summary, UTC timing and a CSV. Missing measurements remain blank. This uses the existing `/api/test` profile and historical instrumentation.
- **train** fits and evaluates the repository's forecast code on archived inputs copied to a temporary location. On current main it uses the validated ten-minute experiment and its persistence, moving-average and ridge comparison. Refs containing the later workload trainer use its pinned requirements and produce the model, metrics, predictions and plot. Training on a fresh trace requires independent validation and a suitable split.

Download the `research-<task>-<run>-<attempt>` artifact from the individual workflow run. Uploads run after failures as well, so check the workflow conclusion and actual command logs before interpreting files. No historical CSV or report is replaced.
