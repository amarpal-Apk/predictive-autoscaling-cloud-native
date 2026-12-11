# Workload prediction

This offline experiment predicts the request-rate observation about 30 seconds ahead from the four existing legacy CSVs. The target is the Prometheus one-minute rolling request rate. It represents observed service traffic and can smooth peaks or undercount offered traffic under saturation.

From the repository root with Python 3.12, create a virtual environment outside the checkout, then install the pinned dependencies:

```bash
python -m venv /tmp/workload-venv
source /tmp/workload-venv/bin/activate
python -m pip install -r ml/training/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$(mktemp -d)"
python -m unittest discover -s ml/training -v
python -m ml.training.train_workload --run-id "$(date -u +%Y%m%dT%H%M%SZ)"
```

Use a new UTC run ID for each run. The command refuses to overwrite an existing run directory. It saves input hashes, validation and test metrics, predictions, a graph, the model, and source hashes in `experiments/results/workload-prediction-<run-id>/`. Use `--output-root` to direct repeat checks outside the repository.

## Data and evaluation

- Input timestamps must be strictly increasing UTC within a workload. Each input is processed separately. Split at a counter drop or any interval outside 4–6 seconds. Six subsequent observations must span 28–32 seconds.
- Request-rate features use the current rate, lagged observations at one, three and six steps, and trailing three- and six-observation means and population standard deviations. Use current p95 latency and JVM memory. Convert the cumulative request counter to a per-second delta from adjacent valid samples. Across gaps, resets and missing counters the delta remains missing.
- Exclude examples with incomplete request-rate features or a missing target. Preserve missing optional features and fit their median imputer on training data only. An optional feature absent throughout training has no learned median and uses zero via Scikit-learn's empty-feature policy. The raw CSVs remain intact.
- Select using leave-one-workload-out validation across constant, ramp-up and spike. Choose the lowest mean MAE across the three held-out workloads and refit on all three development workloads. Linear Regression and Random Forest give each training workload equal total sample weight. Persistence predicts the latest observed rate. Negative learned predictions are clipped to zero.
- Evaluate all three candidates on identical origins in the untouched periodic workload after freezing selection. Report MAE, RMSE and R². R² is undefined for a constant target. The test labels never enter fitting or selection. Adjacent windows within a workload overlap, so the scored rows are correlated.

The saved joblib file contains the selected estimator with its fitted preprocessing, feature order, horizon and package versions. Load trusted artifacts only. For offline inference, pass observations through `preprocess` and `make_features` from `ml.training.workload`. Use origins with complete `RATE_FEATURES`, then call `predict(bundle["estimator"], origins)` from `ml.training.train_workload`. This applies the same feature order and nonnegative clipping used for evaluation.

This experiment supplies a reproducible offline comparison. The single periodic holdout and smoothed target limit conclusions about generalization, peak demand and autoscaling. See the [recorded run and outcome](../../docs/PROJECT_STATUS.md#step-3-workload-prediction).
