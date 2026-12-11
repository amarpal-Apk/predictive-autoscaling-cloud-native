# Milestone 4 — Constant-10m Forecasting Evaluation

Run ID: `20261028T105604Z`

## Forecasting problem and method

The target is `api_request_rate_rps` from `experiments/datasets/constant-10m-traffic.csv`. Each forecast is a
one-sample-ahead prediction (approximately five seconds to the next sample) of
the next Prometheus rolling-rate observation; it is not an exact count of
requests in the next five seconds.

Model candidates use the most recent one, two, or three observed target
values. No current/future timestamp metrics or other contemporaneous
measurements are used. A regularized linear autoregression was selected by
validation MAE, with ties broken by validation RMSE, then fewer lags, then
lower alpha. The selected model is `ridge_autoregression_3` with alpha
`1e-06`. Each candidate was fit on training rows only;
after selection, coefficients were refit on train plus validation before the
final test. No preprocessing or scaling was used.

The first 3 rows are used only to initialize
lag history and are not scored. All methods use the same test timestamps and
the same observed prior target history for one-step walk-forward forecasts.
The persistence baseline uses the latest observed sample. The moving-average
baseline averages the latest three observed samples.
The first validation forecast uses only preceding training observations as lag
history; the first test forecast uses only preceding validation observations.
This is one-step walk-forward evaluation, where actual prior samples are
available before forecasting the next sample.

## Why the original ridge result was poor

The training target standard deviation was
1.194268 RPS, compared
with 0.000214 in
validation and 0.000185
in test. Training includes startup/transition values down to
0.000000 RPS, while validation and test are near
the steady 5 RPS level. This is a distribution shift between training and
evaluation periods.

The earlier fixed-alpha model used alpha 1.0 on unscaled lag coefficients.
Its training-plus-validation fit has an intercept of
0.454557 and lag
coefficients summing to
0.910559; the
unpenalized intercept plus shrunken slopes explains the prediction-level bias
in the historical run. Its validation MAE/RMSE was
0.010388/
0.010393
RPS. This is excessive regularization for the raw feature scale, not
numerical instability. The historical test result remains in the prior,
unchanged run artifacts; this evaluation does not retune against or repeat it.

## Model selection on validation data only

All candidates were trained on the training partition only and scored on the
same validation timestamps. The final test partition was not used for
selection.

| Lag features | Alpha | Validation MAE (RPS) | Validation RMSE (RPS) |
|---:|---:|---:|---:|
| 3 | 1e-06 | 0.000459 | 0.000622 |
| 3 | 0.0001 | 0.000461 | 0.000626 |
| 3 | 0.001 | 0.000493 | 0.000662 |
| 3 | 0.01 | 0.001021 | 0.001134 |
| 3 | 0.1 | 0.001267 | 0.001319 |
| 2 | 0.01 | 0.001297 | 0.001384 |
| 2 | 0.001 | 0.001879 | 0.001941 |
| 2 | 0.0001 | 0.001938 | 0.001998 |
| 2 | 1e-06 | 0.001944 | 0.002004 |
| 2 | 0.1 | 0.003594 | 0.003621 |
| 3 | 1 | 0.010388 | 0.010393 |
| 1 | 1 | 0.019236 | 0.019239 |
| 2 | 1 | 0.020047 | 0.020049 |
| 1 | 0.1 | 0.022882 | 0.022884 |
| 1 | 0.01 | 0.023249 | 0.023251 |
| 1 | 0.001 | 0.023286 | 0.023288 |
| 1 | 0.0001 | 0.023290 | 0.023292 |
| 1 | 1e-06 | 0.023290 | 0.023292 |

Validation persistence MAE/RMSE was
0.000227/
0.000326 RPS; the
moving-average baseline was
0.000191/
0.000286 RPS.
Even the best regularized regression candidate did not beat either baseline
on validation.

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
| ridge autoregression 3 | 24 | 0.000405 | 0.000509 |

The model degraded relative to persistence. The selected model did
not beat
the moving-average baseline on both test metrics. Relative improvement versus
persistence is
-127.16186037231333% for MAE and
-91.64391058716538% for RMSE
(positive percentages mean lower error). MAPE is not reported because the
target includes zero-valued samples. The full target range is
0.000000–5.036913
RPS, with 33 unique observed
values and 4 zero-valued samples.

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
