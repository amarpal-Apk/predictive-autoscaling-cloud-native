# Milestone 4 Specification â€” Predictive Forecasting Model

**Project:** Design and Development of an Intelligent API-Driven Cloud-Native Microservices Architecture with Predictive Autoscaling
**Repository:** `D:\Mtech-project`
**Prerequisite:** Milestone 3 â€” Reliable Experimental Dataset (committed as `067f917`)
**Milestone status:** Not started
**Primary outcome:** Build a reproducible, leakage-safe forecasting pipeline that predicts near-future API traffic, compares a forecasting model against simple baselines, and saves auditable evaluation results without modifying historical data.

---

## 1. Context and known project state

The project repository is `D:\Mtech-project`.

Known architecture and tooling:

- Java 17 + Spring Boot API: `http://localhost:8080/api/test`
- Spring Boot Actuator / Micrometer metrics
- Prometheus: `http://localhost:9090`
- k6 load tests under `load-tests/k6/`
- Metrics datasets under `experiments/datasets/`
- Python execution should use Docker; do not require a local Windows Python installation.
- Existing forecasting code is under `ml/`, including:
  - `ml/prepare_dataset.py`
  - `ml/analyze_dataset.py`
  - `ml/baseline_forecast.py`
  - `ml/moving_average_forecast.py`
  - `ml/evaluate_baselines.py`
  - `ml/evaluate_constant_5m.py`
  - `ml/evaluate_steady_state.py`
- Existing historical dataset: `experiments/datasets/processed/traffic-dataset.csv`
- Milestone 3 dataset: `experiments/datasets/constant-10m-traffic.csv`
- Milestone 3 validation report and k6 summary are under `experiments/results/`, with timestamped names.
- Existing baseline evaluation outputs are under `experiments/datasets/processed/`.

These paths are based on the known project state. **Copilot must inspect the actual repository and current Git status before relying on this list.** If a path is missing or different, report that rather than inventing files or results.

## 2. Scope

### In scope

1. Inspect the existing ML scripts, datasets, validation reports, dependency setup, and Git state.
2. Define the forecasting target explicitly: near-future API request rate (`api_request_rate_rps`) from the Milestone 3 dataset, if the column is present and validated.
3. Use chronological train/validation/test splitting, or a documented chronological holdout if the dataset is too small for three splits.
4. Prevent data leakage during feature engineering, scaling, model selection, and evaluation.
5. Reproduce simple baseline forecasts on the same evaluation window as the candidate model.
6. Train and evaluate at least one suitable predictive model.
7. Compare results with MAE and RMSE, and optionally report MAPE only if safely defined for zero/near-zero targets.
8. Save predictions, metrics, configuration, and an evaluation report to new files without overwriting prior outputs.
9. Add reproducible commands and a short limitations discussion.
10. Use Docker to run Python-based checks and experiments.
11. Keep changes small, reviewable, and scoped to Milestone 4.

### Out of scope

- Implementing autoscaling or changing Docker/Kubernetes architecture.
- Claiming the model is production-ready based on one short experiment.
- Treating 120 highly correlated samples from one ten-minute constant-load run as sufficient evidence of general forecasting performance.
- Randomly shuffling time-series rows before splitting.
- Training on future observations or using target-derived information to choose evaluation rows.
- Replacing, deleting, or rewriting historical datasets.
- Committing or pushing changes without explicit user confirmation.

## 3. Required workflow

### Step 1 â€” Inspect before editing

Before making changes:

- Run `git status --short` and `git log -1 --oneline`.
- Inspect the current contents of `ml/`, `experiments/datasets/processed/`, and `experiments/results/`.
- Read the Milestone 3 validation report and confirm the exact columns in `experiments/datasets/constant-10m-traffic.csv`.
- Inspect existing baseline scripts and dependency files (`requirements.txt`, `pyproject.toml`, Docker configuration, if present).
- Check whether the Milestone 3 commit is present; do not assume a clean worktree.
- Do not use `git add .`, destructive cleanup, or edits to existing raw datasets.

**Deliverable:** A concise inventory of available data, existing model code, dependencies, and proposed new/modified files. Stop and ask the user if the required target column or dataset is unavailable.

### Step 2 â€” Define the prediction problem

Use the Milestone 3 dataset as the primary dataset if its validation report and CSV are present and consistent.

- Target: `api_request_rate_rps`.
- Prediction horizon: one sample ahead, i.e. forecast the next approximately five-second sample.
- Input features must use only current and past information available at forecast time.
- Do not use `request_rate_rps`, CPU, memory, latency, or other metrics from the future target timestamp as predictors.
- Do not claim this predicts the exact number of requests in the next five seconds: Prometheus `rate(...[1m])` is a rolling one-minute estimate sampled every five seconds.
- Because this is a constant-load experiment, state clearly that it mostly measures behavior near a fixed 5 RPS workload and cannot establish performance under ramps, spikes, or general traffic patterns.

If `api_request_rate_rps` is absent or has validation failures, stop and report the issue instead of silently switching to a different target. A secondary analysis using a different dataset/target requires a clearly documented reason and must not be presented as the primary Milestone 4 result.

### Step 3 â€” Build a leakage-safe chronological split

- Preserve timestamp order.
- Never randomly shuffle time-series rows.
- Prefer chronological train/validation/test partitions such as 60%/20%/20% if the number of valid samples supports it.
- If only a chronological train/test split is defensible due to limited data, document the rationale.
- Fit any scaler or transformation using training data only.
- Select hyperparameters using training/validation data only.
- Do not inspect test results to choose features or tune model parameters.
- Create lag features and rolling features with correct shifts so no future target value enters the inputs.
- Record the exact timestamps and sample counts for each split.
- If the effective sample size is too small for a credible learned model, run a small exploratory comparison and explicitly state that the results are preliminary; do not exaggerate the conclusions.

### Step 4 â€” Establish fair baselines

Evaluate at least these baselines on exactly the same test timestamps as the candidate model:

1. **Persistence / previous-sample baseline:** forecast the next value using the latest observed target value.
2. **Moving-average baseline:** forecast using the mean of the latest three observed target samples, using only observations available at prediction time.

- Ensure all methods use identical test rows.
- Ensure baselines do not accidentally use future observations.
- Calculate MAE and RMSE.
- If existing baseline code cannot be reused safely, write a focused new evaluator rather than making broad changes to historical scripts.
- Clearly distinguish new results from earlier preliminary results.

### Step 5 â€” Implement at least one predictive model

Inspect existing code first and reuse useful components where reasonable. Choose the simplest defensible model based on data size and installed dependencies.

Recommended options:

- A regularized linear regression using lag features, or
- A small tree-based regression model if an appropriate dependency is already available.

Do not add a heavy deep-learning framework for this small dataset without a clear justification.

Requirements:

- Use only past target values and/or features that are genuinely available at prediction time.
- Keep feature engineering deterministic and documented.
- Avoid target leakage through rolling windows, scaling, imputation, feature selection, or split construction.
- Record model name, feature names, hyperparameters, and random seed if applicable.
- If adding a dependency, explain why it is needed and update the project dependency instructions carefully.
- The learned model is an exploratory prototype, not a production autoscaling controller.

### Step 6 â€” Evaluate and report

Report at minimum:

- MAE in RPS
- RMSE in RPS
- Number of test samples
- Test timestamp range
- Baseline and model metrics on the same test rows
- Relative improvement or degradation versus persistence baseline, calculated carefully and only when baseline error is nonzero
- Any missing values, dropped rows, or preprocessing decisions
- A clear statement about the dataset's limited size and constant-load nature

Do not claim the model is better unless the metrics support it. If the simple baseline wins, report that honestly and explain that this is a valid result.

Avoid relying on MAPE when target values can be zero or close to zero. If reporting MAPE, define how zero values are handled and justify the choice.

### Step 7 â€” Save new artifacts without overwriting

Use unique filenames and refuse to overwrite existing files. Suggested names (adjust if collisions exist):

- `experiments/datasets/processed/milestone4-constant-10m-predictions.csv`
- `experiments/datasets/processed/milestone4-constant-10m-metrics.json`
- `experiments/results/milestone4-forecasting-report.md`
- `experiments/results/milestone4-run-metadata.json`

If any suggested output already exists, choose a timestamped or otherwise unique name. Never delete or replace the Milestone 3 raw dataset, validation report, k6 summary, or previous baseline outputs.

Predictions CSV should include, where applicable:

- `timestamp_utc`
- `split`
- `actual_api_request_rate_rps`
- `persistence_prediction_rps`
- `moving_average_3_prediction_rps`
- `model_prediction_rps`

Metrics JSON should include:

- experiment/dataset path
- target and horizon
- split timestamps and sample counts
- feature list
- model name and configuration
- per-method MAE/RMSE
- validation status
- limitations

The report should explain the methodology, split design, results table, comparison to baselines, and limitations in plain language suitable for the M.Tech dissertation.

### Step 8 â€” Add reproducible validation and execution

- Add or update focused scripts under `ml/` using the repository's existing conventions.
- Use Docker Python for execution; do not require local Python.
- Provide exact PowerShell commands for running the pipeline.
- Run syntax checks and available tests.
- Validate output JSON/CSV can be parsed.
- Check that prediction timestamps are ordered and match across methods.
- Verify no output was overwritten and that historical files are unchanged.
- Check for obvious leakage, including accidental random splitting and unshifted rolling target features.
- Do not fabricate results if Docker, dependencies, or input files are unavailable. Report blockers.

### Step 9 â€” Review research limitations

The final report must explicitly acknowledge:

- Only one ten-minute constant-load run is being used as the primary dataset.
- There are 120 closely spaced samples, and neighboring observations are autocorrelated.
- The target is a Prometheus one-minute rolling rate, not exact five-second request counts.
- Results may not generalize to ramp-up, periodic, burst, or production traffic.
- A future milestone should evaluate the model on separately collected ramp-up/spike/periodic workloads before drawing broad conclusions.

Do not implement autoscaling in this milestone.

### Step 10 â€” Review changes; do not commit automatically

Before asking for approval:

- Run `git status --short`.
- Run `git diff --stat` and inspect relevant diffs.
- List every created or modified file.
- Confirm historical data files were not changed.
- Report exact commands run, test results, evaluation metrics, limitations, and remaining issues.
- Stage nothing automatically unless the user explicitly requests staging.
- Do not commit or push without explicit user confirmation.

## 4. Acceptance criteria

Milestone 4 is complete only when:

- [ ] Repository, datasets, validation report, existing scripts, and Git status were inspected before editing.
- [ ] The prediction target and one-step horizon are explicitly defined.
- [ ] Chronological split is used, with no random shuffling.
- [ ] Feature construction and preprocessing avoid future information.
- [ ] Persistence and moving-average baselines are evaluated on the same test timestamps as the model.
- [ ] At least one appropriate predictive model is evaluated, or a documented data/dependency blocker prevents it.
- [ ] MAE and RMSE are reported for all methods on the same test samples.
- [ ] Predictions, metrics, run metadata, and a readable report are saved under unique filenames.
- [ ] Scripts and output files pass the available syntax/parse/consistency checks.
- [ ] Existing datasets and previous results remain unchanged.
- [ ] Limitations are clearly documented; no unsupported production or generalization claims are made.
- [ ] The exact changed files, commands, metrics, tests, and remaining issues are reported.
- [ ] No commit or push occurs without user approval.

## 5. Instructions for GitHub Copilot

Read this specification completely. Work step by step and inspect the repository before editing. Start with Step 1 and report the current state, evidence from the actual files, and proposed changes. Then implement in small reviewable stages.

Preserve all existing data and scripts. Do not use `git add .`, do not overwrite existing outputs, do not fabricate experiment results, and do not commit or push without explicit confirmation. Use Docker for Python commands. If the dataset is too small for a credible learned model, still run a carefully scoped exploratory comparison if feasible and clearly state its limitations. If any acceptance criterion cannot be met, report it honestly instead of marking the milestone complete.

At the end, provide:
1. Exact files created or modified.
2. Exact commands run and their outcomes.
3. Baseline and model MAE/RMSE results on the same test set.
4. Validation checks and any failures.
5. Limitations and recommended next step.
6. Git status and a proposed commit message, without committing.
