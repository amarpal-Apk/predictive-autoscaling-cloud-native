# Repository analysis and status

Latest audit closure starts from main at `5dc0901`. The Spring Boot Order Service, PostgreSQL full profile, database-free demo, Python prediction and scaling application, HPA, and both dashboards are implemented. The [final audit](FINAL_AUDIT_REPORT.md) and [defect record](DEFECT_RESOLUTION_REPORT.md) track validation and remaining work. The Windows/WSL2 rehearsal remains pending.

## PR #19 release blockers

The [release follow-up](FINAL_AUDIT_REPORT.md#pr-19-follow-up) records the HPA warm-up and dependency-download root causes, the shared-image integration check, and the compatible Maven upgrades. The [dependency triage](DEPENDENCY_ADVISORY_TRIAGE.md) records why both critical Spring Web MVC matches remained open in the Boot 3 build. The patched image has a new identity. Prepare the isolated laptop environment if needed, then qualify that image and rehearse before declaring live readiness. Archived experiments retain their original image identities.

Hosted reactive verification passed on the patched image with a real 1→2→1 HPA transition, zero failed requests or dropped iterations across 18,053 requests, and a successful qualification-receipt handoff to PREDICTIVE and back to FIXED. Local capacity, stability and rehearsal remain unverified. PR #19 remains draft pending release blocker disposition. [Hosted verification](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49066634159)

## Step 24 final handoff

The [borrowed-laptop handoff](FINAL_HANDOFF.md) and [release manifest](RELEASE_MANIFEST.json) identify the exact hardened Step 21 bundle. [Read-only staging](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49107260904) passed. Independent review, durable distribution, title-page confirmation and the borrowed-laptop gates remain pending. PR #19 stays draft. See the [final audit](FINAL_AUDIT_REPORT.md#step-24-repository-audit).

## Step 22 guided presentation

The [guided sequence](15_MINUTE_DEMO.md) passed its [hosted presentation and browser checks](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49100149747) using the exact Step 21 images. Live predictive scale-up and scale-down, interruption recovery to FIXED, and the failure-path checks are recorded. The replacement laptop still needs qualification, stability and a timed walkthrough. The academic package is recorded in [Step 23 documentation quality](academic/DOCUMENTATION_QUALITY.md).

## Step 21 clean-runner validation

The [Step 21 validation](STEP_21_VALIDATION.md) passed all seven hosted CI jobs. Both hardened application images passed the image severity policy with zero scan findings. The same bundle passed clean deployment, regression, both autoscaling policies, dashboards and the continuous 30-minute predictive soak. The replacement laptop still needs independent review, image import, node-specific qualification, stability and rehearsal. PR #19 remains draft.

## Step 20 Spring MVC security update

Both critical Spring Web MVC findings are fixed by version in the Boot **4.0.10** build with Spring MVC **7.0.11**. The prior images remain affected by version. Cloud Java, PostgreSQL and demo smoke checks passed. The [Step 20 hosted workflow](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49080878721) passed all six jobs. The packaged JAR advisory screen had zero matches. The hosted image scan reported six distinct high-severity Order Service Alpine findings. Isolated use and independent review remain required. See the [Step 20 audit](FINAL_AUDIT_REPORT.md#step-20-security-review) and [remediation bundle](CONTAINER_IMAGES.md#step-20-spring-mvc-remediation-bundle).

## Portable deployment

The [portable deployment interface](DEPLOYMENT_GUIDE.md) and [versioned image bundle](CONTAINER_IMAGES.md#durable-distribution-for-portable-deployments) prepare the project for a replacement laptop. The [hosted Kind portable job](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49075613174/job/150959381583) verified a clean deployment, repeat start, context and ownership guards, both image identities, and repeat cleanup preserving unrelated resources. Its 60 RPS qualification activated live PREDICTIVE and observed 1→2→1 Ready replicas under 14,149 requests with zero HTTP failures and 17.62 ms P95. It returned to FIXED. Physical laptop setup, qualification and rehearsal remain open. Step 21 superseded the Step 20 application images. Independent review and the laptop gates still apply.

The same [hosted workflow](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49075613174) passed image build, dashboard, reactive and regression. Reactive HPA independently captured 1→2→1 and logged 18,051 requests with zero failures and zero dropped iterations. [Reactive evidence](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49075613174/artifacts/16660104403) · [Portable evidence](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/49075613174/artifacts/16660442915)

## Demo release integration

See the [release validation record](FINAL_INTEGRATION.md) for preservation checks, hosted integration and stability measurements, and the remaining local laptop gate. The [demo guide](DEMO_GUIDE.md) has the exact WSL2/K3s rehearsal and fallback commands.

## Final autoscaling research evaluation

The [final research evaluation](EXPERIMENT_RESULTS.md) compares fixed, reactive and predictive policy behavior across 24 completed hosted Kind trials. All eight runner blocks qualified at 70 RPS before the comparison. The predictive policy used fewer configured replica-seconds than reactive HPA in seven blocks, but every dynamic first scale-up used the current-rate guard after the demand crossing. The [live model evaluation](research/LIVE_MODEL_EVALUATION.md) and [test plan](TEST_PLAN.md) document scoring coverage, resource and latency measurements, and remaining limits on claims from this experiment.

The [research workflow](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958992647) built and reused checksum-verified commit-tagged images. The [separate lightweight Kubernetes validation](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48959187852) passed regression, dashboard and reactive checks. The reactive check passed on rerun after the first attempt recorded one dropped iteration. GitHub reported the older Remote CI workflow as manually disabled, so its previous PostgreSQL verification remains historical.

## Hello endpoint workload datasets

[Hosted run 48767369134](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48767369134) collected eight 180-second hello workloads across two independent one-replica demo batches, with the 70 RPS calibrated ceiling, enforced 200m/256 MiB limits, unchanged JVM/Tomcat settings, and no autoscaling. Imported evidence includes 288 five-second samples, 48,159 k6 requests, 0 failed requests and 0 drops. 8 of 8 datasets passed the quality gate. No missing cells were found in the saved CSVs. See the [dataset protocol and actual results](HELLO_WORKLOAD_DATASETS.md). Historical datasets were preserved.

## Reactive HPA comparison

Order Service has a Metrics Server-backed CPU HPA. The [mode switching and calibration guide](REACTIVE_HPA.md) describes the CPU target calibration, the 1–2 replica policy, and the hosted comparison checks.

## Predictive Kubernetes autoscaling

The existing predictor now contains a bounded Order Service controller and a native read-only dashboard. The Kubernetes base deploys it in dry-run until the operator qualifies the current runtime and opts into scale writes. See the [controller, calibration and operating instructions](PREDICTIVE_AUTOSCALING.md).

## Real-time workload prediction

The [Compose predictor](REALTIME_PREDICTION.md) uses the published Linear Regression model for 30-second forecasts after six consecutive five-second observations. It provides health, status, forecast and Prometheus endpoints. The final evaluation above records live forecast accuracy and matched policy comparisons.

Cloud verification passed seven predictor tests and 13 existing training tests. Both Compose variants rendered and the predictor image built and started. A live smoke test verified the sum of two independently scraped Order Service request rates and returned a forecast timestamped 30 seconds ahead. With Prometheus stopped, the forecast endpoint returned HTTP 503 with a null forecast and freshness false. The Compose resource limits were reflected in Docker container settings. The Cloud Docker daemon used the `none` cgroup driver, so runtime enforcement of the 50m CPU and 64 MiB memory limits remains unverified.

## Remote CI and hello capacity

- [Remote CI run 48732861304](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48732861304) passed Maven compilation/tests, Python tests, Docker build and Compose validation, and temporary Kind manifest validation with PostgreSQL-backed HTTP integration.
- [Enforced-limit capacity run 48732188504](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48732188504) confirmed 400 offered RPS for 60 seconds on one demo instance and passed a separate 280 RPS headroom trial. There were zero failed checks, dropped iterations and restarts. 400 RPS was the sweep ceiling. The absolute maximum and Windows/WSL2 capacity remain unmeasured.
- [Extended enforced-limit run 48761382759](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48761382759). 100 offered RPS passed the 60-second confirmation. The 70 RPS headroom stage also passed for 60 seconds. The safety guardrail stopped escalation before 400 RPS.
- See the [calibration protocol and measurements](CAPACITY_CALIBRATION.md), [resource settings](RESOURCE_BUDGET.md) and [remote workflow instructions](REMOTE_EXECUTION.md). Historical tests and datasets retain their original resource and workload conditions.

## Historical December 11 repository audit and pre-implementation baseline

This audit used the existing configured repository, `amarpal-Apk/predictive-autoscaling-cloud-native`, for the project also referred to as intelligent-cloud-native-autoscaling. Latest GitHub `main` resolved to `0348ef8`. The inspected checkout was `refactor/final-lightweight-architecture` at `5c623d7`, with local Java and Docker baseline repairs. The revised documentation is stacked on the still-open ML PR at `02de15d` to retain its references while replacing the proposed stateless-only architecture from PR #2. Subsequent milestone branches must start from the latest `main`.

| Area | State | Evidence and gap |
| --- | --- | --- |
| Order Service and PostgreSQL | Complete for existing baseline | Existing CRUD, entities, repositories and business logic were inspected. Previous Cloud verification recorded 13 Java tests and live PostgreSQL, REST and health checks. Baseline repairs remain present as local changes. |
| Hello workload and optional database | Pending | Current routes include `/api/test` and order APIs. `/api/hello` is absent. Startup, Compose ordering and readiness currently depend on PostgreSQL. Database-free demo mode and the revised JVM, thread and Kubernetes settings are unvalidated. |
| Compose, observability and load generation | Partial for final demo | Existing Compose and Prometheus configs, k6 scripts, dataset collection and reports are reusable. K3s per-pod scraping, Grafana deployment and hello-specific workloads are pending. |
| Forecasting | Completed offline, partial for final demo | The archived 30-second comparison, saved Linear Regression artifact and tests are present. The model trailed persistence on the periodic holdout. New hello data and forecast calibration are pending. |
| Kubernetes and control | Partial testbed only | Existing kind manifests and benchmark scripts are present. Single-node K3s, HPA comparison, live Python scaling, independent HTML dashboard and the two-replica resource calibration are pending. |
| CI and laptop readiness | Pending | No runnable GitHub Actions workflow was found. No 15-minute run has been measured on the specified Windows 11/WSL2 hardware. |

For this audit, eight existing Python tests passed, the existing Compose monitoring configuration rendered, and document link and budget checks passed. Java compilation, new training, live services, and K3s experiments were outside this documentation check.

The [plan](PROJECT_PLAN.md) lists the remaining work and acceptance checks. The [resource budget](RESOURCE_BUDGET.md) lists the requirements to validate before freezing the experiment baseline. The historical checks below remain evidence for their original revision and settings.

## Cloud baseline repair and verification

Validated on 2026-12-11 on the `0348ef8` checkout with the baseline repairs in the working tree. Java stays at 17 and Spring Boot stays at 3.5.0. The container and tests use Maven 3.9.9. The isolated Compose project used PostgreSQL 17.12, Prometheus 3.5.0 and Compose 2.40.3.

| Check | Observed result |
| --- | --- |
| Compilation, unit and MVC tests | Clean Java 17 package succeeded. 13 tests ran, with 0 failures, 0 errors and 0 skips. Removed duplicate Actuator and Micrometer registry declarations. Added tests for missing and malformed bodies and fractional quantities. Fractional inputs now return HTTP 400 instead of being truncated. |
| Dockerfile and Compose | Multi-stage image built with Maven checksum verification and TLS validation. Docker DNS could not initially resolve the Cloud outbound proxy. Passing a build-time proxy host mapping, Maven settings and the Java trust store allowed the build. The PostgreSQL, Order Service and optional Prometheus containers all reported healthy. Loopback health checks bypass the injected outbound HTTP proxy. |
| PostgreSQL and REST | `psql` connected to the `orders` database. The live smoke created an order with HTTP 201, retrieved and listed it, and observed HTTP 400 for invalid quantities and HTTP 404 for an unknown ID. |
| Database outage and recovery | Stopping PostgreSQL returned readiness HTTP 503 DOWN and liveness HTTP 200 UP. Restarting PostgreSQL restored readiness and the test order persisted without restarting the API. The direct readiness request waited for the default 30-second Hikari connection timeout during the outage. Compose marks a probe attempt as failed after its five-second timeout. |
| Actuator and monitoring | Overall health, readiness and liveness reported UP with PostgreSQL running. `promtool` accepted the running configuration. The smoke verified the Micrometer HTTP timer, scraped target UP, and queried the `/api/test` HTTP 200 counter and latency histogram from Prometheus. |
| Existing k6 scripts | k6 0.57.0 inspected all 10 checked-in scripts. Each ran against the Compose API with 1 VU and 2 iterations. All 20 HTTP checks passed. These short runs validated script loading and requests. The unmodified 90-second `ramp-up.js` schedule also ran to completion with 704 of 704 HTTP checks passing, zero dropped iterations, and 4.49 ms request p95 on this Cloud host. This was a baseline check of `/api/test`. |

### Reproduction commands

From the repository root, use Java 17 for Maven. To avoid conflicting with another Compose project, use a separate project name and available host ports.

```bash
mvn -B -ntp -f services/order-service/pom.xml clean package
export ORDER_SERVICE_HOST_PORT=13000 POSTGRES_HOST_PORT=15432 PROMETHEUS_HOST_PORT=19090
docker compose -p order-baseline-check --profile monitoring -f infrastructure/docker/compose.yaml config --quiet
docker compose -p order-baseline-check --profile monitoring -f infrastructure/docker/compose.yaml up --build -d --wait
python3 services/order-service/src/test/smoke.py \
  --api http://127.0.0.1:13000 --prometheus http://127.0.0.1:19090
docker compose -p order-baseline-check --profile monitoring -f infrastructure/docker/compose.yaml \
  exec prometheus promtool check config /etc/prometheus/prometheus.yml
```

On Codex Cloud the host build used the installed JDK and the verified cached Maven repository with `-o -Dmaven.repo.local=/workspace/.cloud-order-tools/maven-repository`. The image was built separately and then Compose used `up -d --no-build --wait`. If BuildKit cannot resolve the configured Cloud proxy, resolve it on the host and pass `--add-host <proxy-host>:<resolved-address>` to the build. The optional file mounts below keep proxy settings and trust out of the image. Use the Cloud environment's managed Docker socket.

```bash
docker build \
  --add-host "<proxy-host>:<resolved-address>" \
  --secret "id=maven_settings,src=<maven-settings-xml>" \
  --secret id=maven_truststore,src=/etc/ssl/certs/java/cacerts \
  -t order-baseline-check-order-service services/order-service
```

To reproduce all k6 script checks in that project, explicitly target the API on the Compose network. The UID override permits reads from the private checkout in rootless Cloud Docker.

```bash
(
set -e
for script in load-tests/k6/*.js; do
  docker run --rm --user 0:0 --network order-baseline-check_default \
    -v "$PWD/load-tests/k6:/scripts:ro" \
    -e BASE_URL=http://order-service:8080 -e NO_PROXY=order-service -e no_proxy=order-service \
    grafana/k6:0.57.0 run --vus 1 --iterations 2 "/scripts/${script##*/}"
done
)
docker compose -p order-baseline-check --profile monitoring -f infrastructure/docker/compose.yaml down
```

To repeat the full ramp-up, use the same container command for `/scripts/ramp-up.js` and omit `--vus 1 --iterations 2`. Full-duration runs of the other scripts and comparative experiments remain pending, along with portable Milestone 5 collection, replica calibration, and Kubernetes testing. The baseline validation uses a single app replica. Archived experiment results are unchanged. Docker execution worked in Cloud, so this step did not require a GitHub Actions fallback.

## Step 3 workload prediction

Run `20261211T054114Z` evaluated a nominal 30-second forecast on the existing constant, ramp-up, spike, and periodic CSVs. From 569 recorded observations, 495 examples were eligible, including 24 in the held-out periodic test. The constant capture had four off-cadence boundaries and two missing metric cells. No source counter reset was observed. Unit tests cover reset and gap handling. Feature history and labels stay within each segment. The realized horizons ranged from 29.962 to 30.026 seconds.

| Model | Mean development MAE (RPS) | Periodic test MAE (RPS) | Test RMSE (RPS) | Test R² |
| --- | ---: | ---: | ---: | ---: |
| Persistence | 4.019 | 2.044 | 2.850 | -4.285 |
| Linear Regression | 1.960 | 2.841 | 3.407 | -6.551 |
| Random Forest | 3.861 | 1.547 | 2.005 | -1.614 |

Linear Regression was selected by leave-one-workload-out MAE over constant, ramp-up and spike and refit on those three workloads. Random Forest led on the periodic holdout. Selection stays frozen to avoid tuning on the test workload. The chosen model trailed persistence on this holdout, and all test R² values were negative. The data supports an offline comparison of 30-second forecasts of the one-minute rolling rate. More independent runs and a demand signal that preserves peaks are needed before using this model to make scaling decisions.

Cloud verification ran all eight Python tests. See the [training and test commands](../ml/training/README.md), [quality and evaluation metrics](../experiments/results/workload-prediction-20261211T054114Z/metrics.json), [predictions](../experiments/results/workload-prediction-20261211T054114Z/predictions.csv), [prediction graph](../experiments/results/workload-prediction-20261211T054114Z/actual-vs-predicted.png), and [selected model](../experiments/results/workload-prediction-20261211T054114Z/model.joblib).

## Development history

| Commits | What they establish |
| --- | --- |
| `d1b577b`, `ab35557`, `6b84269` | Project scaffold and service layout, followed by Actuator and Prometheus instrumentation. |
| `50c078d`, `efbd713`, `46002db`, `b35ba4b`, `fda19b4` | Baseline performance artifacts, workload scripts, Prometheus collection and CPU metrics. |
| `c9bbd49` through `458a41f`, then `a184b17` and `55e740f` | Combined datasets, baseline forecasts and chronological evaluation, followed by the five-minute dataset and its evaluation. |
| `067f917`, `081c5e4`, `789d393` | Validated ten-minute constant run, exploratory leakage-aware forecast, and Milestone 4 specification. |
| `4935082`, `0348ef8` | Milestone 5 collectors and evaluation, then original and repeated workload artifacts and a separate Kubernetes testbed. The latest commit adds 82 files. The order service, Compose stack and Prometheus configuration match the previous application validation baseline. |

## Historical capability inventory at the pre-implementation baseline

| State | Capability | Evidence and limitation |
| --- | --- | --- |
| Complete | Order creation, lookup, listing and API validation | Controller → service → Spring Data PostgreSQL. Current packaging passed 9 MVC and 4 service tests. These tests use mocks. The separate live smoke verifies PostgreSQL-backed REST calls. |
| Complete for single instance | Local Docker development | Compose declares PostgreSQL 17 and one application service, with health checks, memory limits and a PostgreSQL volume. The baseline repair built and ran the stack in an isolated Compose project. |
| Complete for single instance | Monitoring | Actuator, Micrometer and the optional Compose Prometheus profile passed the live smoke. The standalone Docker Desktop scrape file remains supported. |
| Complete as historical tooling | k6 profiles | Baseline, constant, ramp-up, spike, periodic, repeated burst and variable scripts plus saved summaries exist. The default generator calls `/api/test` and the root README now describes that behavior. All scripts loaded and passed short live runs. |
| Partial | Repeatable collection | M5 collector checks endpoint and metric availability, writes run-qualified artifacts, and validator reconciles k6 execution. All eight checked-in M5 runs are `passed_with_warnings`. Originals show 2 ramp-up, 10 spike, 14 burst and 4 variable drops. Repeats report zero drops, with telemetry warnings remaining. These are recorded outcomes. |
| Complete as offline experiment | Forecast baselines and ridge | M4 chronological constant-run and M5 original holdouts replayed from committed inputs. Original holdout scores match, and the current replay includes additional training-run IDs. The frozen-model repeat evaluation reproduced the saved fold metrics, pooled metrics and 270 scored examples. |
| Partial | Capacity and readiness testbed | Kind manifests, scoped benchmark permissions and scripts exist under `infrastructure/kubernetes`. Their README documents the measurement procedure. No committed startup/capacity output was identified, and no cluster run was performed. |
| Blocked by current configuration | Horizontal scaling through Compose | Fixed host port `8080` on every API container prevents additional replicas binding that port. There is no shared entry point, readiness-based routing or discovery for dynamically changing replicas. |
| Blocked on a plain Linux setup | Documented M5 run path | Collector and runner use `host.docker.internal`; the runner assumes PowerShell, Docker and a preloaded k6 image. On this Cloud image, `pwsh`, `k6`, `kind` and `kubectl` were absent on PATH. Use a portable Compose network and a pinned k6 image in M6. |
| Pending | Online prediction, control and comparison | Prediction service, training and scaling controller directories have placeholders. Step 3 provides an offline model artifact. Live forecast/policy integration, actuation, a reactive comparator, and closed-loop results are pending. |
| Pending | Additional services and CI | API gateway and catalog are placeholders. The GitHub workflow directory has no runnable workflow. Additional business services are outside the initial study. |

## What the forecast evidence supports

The archived M4 constant dataset has 120 validated rows. On its 24 scored test examples, the reproduced MAE was 0.000178 RPS for persistence, 0.000164 for the three-sample moving average, and 0.000405 for the selected ridge model. The low absolute errors reflect a nearly constant target. See the [M4 report](../experiments/results/milestone4-forecasting-report-20261028T105721Z.md).

On the four independent M5 repeats, pooled ridge MAE/RMSE was 0.1755/0.2950 RPS, versus 0.5544/0.7824 for persistence and 1.0818/1.4795 for the moving average. This is evidence on the one-minute rolling Prometheus request-rate signal at a nominal five-second horizon, using observed lag samples. Each profile contributes one later run on the same stack. Overlap between rolling windows and missing observations limit interpretation. See the [repeat evaluation and coverage](../experiments/results/milestone5-repeat-forecasting-20261210T161700Z-report.md).

The project objective additionally needs safe per-replica capacity, measured lead time, forecast evaluation at that lead time, and a controlled comparison of actual scaling policies.

## Technical issues and dependencies

- **Build and tests.** Duplicate declarations in the [POM](../services/order-service/pom.xml) are resolved. The new smoke runs against PostgreSQL and Prometheus. A lightweight Java/Python CI job remains future work.
- **Service under load.** Order listing uses unpaginated `findAll()`. The JPA startup setting is `ddl-auto: update`. Check concurrent replica startup and shared connection usage before scaling. The Compose database limits connections to 30, so budget application connection pools across replicas and leave room for tooling. Establish a small reproducible dataset and bounded database-backed endpoint mix for final trials.
- **Compose and monitoring.** The baseline Compose profile uses a pinned Prometheus image and service-name scraping. Add a scalable entry point, portable collector endpoint configuration, and discovery of changing replica counts. Validate aggregated histogram quantiles and counter resets. Keep Actuator and PostgreSQL internal where possible. The Cloud run uses an alternate API port because 8080 is reserved there.
- **Experiment reproducibility.** Legacy `collect-metrics.py` writes fixed workload filenames in overwrite mode. Prefer M5 run IDs and exclusive output paths. Add a portable launcher that preserves receipts, runs preflight, records exact image and hardware details, and naturally fails on nonzero exits. Investigate missing series and separate workload delivery from API successes. Some M5 summaries contain warnings even with zero dropped iterations.
- **Repository hygiene.** Root documentation describes older project state, and the M5 specification's run-status text predates the archived results. Review the unusually named root artifact containing ANSI-colored diff output and the displayed encoding in the M4 specification before future Windows checkouts or documentation publication.
- **Tooling.** The core workflow needs a Java 17 JDK, Maven 3.9+, PostgreSQL 17 and Docker Compose v2. Python 3 standard-library forecasting already runs in Cloud. The full lab additionally needs Prometheus, a compatible pinned k6 binary or image, and an HTTP proxy. PowerShell is specific to the current Windows runner. `kind` and `kubectl` are optional remote tools for the separate testbed. No paid service or ML framework is needed for the initial experiments.
