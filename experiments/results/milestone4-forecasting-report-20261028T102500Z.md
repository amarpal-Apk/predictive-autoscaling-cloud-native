# Milestone 4 — Constant-10m Forecasting Evaluation

Run ID: `20261028T102500Z`

## Forecasting problem and method

The target is `api_request_rate_rps` from `experiments/datasets/constant-10m-traffic.csv`. Each forecast is a
one-sample-ahead prediction (approximately five seconds to the next sample) of
the next Prometheus rolling-rate observation; it is not an exact count of
requests in the next five seconds.

The three model features are the most recent three observed target values
(`lag_1`, `lag_2`, `lag_3`). No current/future timestamp metrics or other
contemporaneous measurements are used. The candidate is a deterministic ridge
autoregression with an intercept and alpha `1.0`.
Hyperparameters were fixed before testing; coefficients were fit on the
training rows for validation and refit on train plus validation before the
final test. No preprocessing or scaling was needed.

The first 3 rows are used only to initialize
lag history and are not scored. All methods use the same test timestamps and
the same observed prior target history for one-step walk-forward forecasts.
The persistence baseline uses the latest observed sample. The moving-average
baseline averages the latest three observed samples.

## Chronological partitions

| Split | Supervised samples | First target timestamp (UTC) | Last target timestamp (UTC) |
|---|---:|---|---|
| train | 69 | 2026-10-28T10:17:25.015534+00:00 | 2026-10-28T10:23:04.950345+00:00 |
| validation | 24 | 2026-10-28T10:23:09.944402+00:00 | 2026-10-28T10:25:04.928749+00:00 |
| test | 24 | 2026-10-28T10:25:09.924157+00:00 | 2026-10-28T10:27:04.906772+00:00 |

## Test results

| Method | Test samples | MAE (RPS) | RMSE (RPS) |
|---|---:|---:|---:|
| persistence | 24 | 0.000178 | 0.000266 |
| moving average 3 | 24 | 0.000164 | 0.000222 |
| ridge autoregression 3 | 24 | 0.007266 | 0.007270 |

The model degraded relative to persistence. Relative change for the model versus persistence is
-39.79934891954947 for MAE and
-26.354813288612796 for RMSE
(positive values mean lower error). MAPE is not reported because the target
includes zero-valued samples.

## Validation and interpretation

Input validation passed: True. The dataset
contains 120 rows; 3
rows were excluded from scored supervised examples for lag initialization.
No rows were dropped for missing or invalid target values. The test set contains
24 samples spanning
2026-10-28T10:25:09.924157+00:00 through
2026-10-28T10:27:04.906772+00:00.

These are exploratory results, not evidence that the model is generally
predictive or production-ready. This analysis uses only one ten-minute constant-load run with 120 closely spaced, autocorrelated samples.

## Limitations and next step

- This analysis uses only one ten-minute constant-load run with 120 closely spaced, autocorrelated samples.
- The target is Prometheus api_request_rate_rps, a rolling one-minute rate sampled every five seconds, not an exact five-second request count.
- The experiment mostly measures behavior near a fixed 5 RPS workload; results may not generalize to ramp-up, periodic, burst, or production traffic.
- The learned autoregressive model is exploratory and is not a production autoscaling controller.
- Evaluate on separately collected ramp-up, spike, and periodic workloads before drawing broader conclusions.
