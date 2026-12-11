# Milestone 5 forecasting on independent repeats

Evaluation run `20261210T161700Z`.

Forecast the next observation of the Prometheus one-minute rolling API request rate at a nominal five-second horizon. Ridge was fitted once on the four original workload runs and then frozen. The four later repeat runs were held out of fitting and model selection. Test forecasts use observed prior samples within the held-out run. The three-lag ridge model uses the fixed Milestone 4 alpha of 1e-6 and clips negative predictions to zero. Persistence uses the last observation, and the moving-average baseline uses the last three. All methods are scored on the same timestamps.

| Held-out run | Scored rows | Persistence MAE / RMSE | Moving average MAE / RMSE | Ridge MAE / RMSE |
| --- | ---: | ---: | ---: | ---: |
| ramp-up | 53 | 0.5867 / 0.7448 | 1.1080 / 1.4147 | 0.1343 / 0.1873 |
| spike | 67 | 0.6257 / 0.9496 | 1.2413 / 1.8421 | 0.1582 / 0.2759 |
| repeated-burst | 73 | 0.5830 / 0.8677 | 1.1494 / 1.5700 | 0.3059 / 0.4591 |
| variable | 77 | 0.4430 / 0.5161 | 0.8610 / 1.0042 | 0.0953 / 0.1222 |
| Pooled | 270 | 0.5544 / 0.7824 | 1.0818 / 1.4795 | 0.1755 / 0.2950 |

All errors are in RPS. Ridge had the lowest pooled MAE. Ridge had the lowest pooled RMSE. Pooled metrics weight each eligible test timestamp equally.

## Coverage and missing data

The first three observations of each run are used only as lag history. Examples with a missing target, missing lag, or an irregular interval within the four-row window are omitted. Original timestamps and raw values are preserved.

- ramp-up, `20261210T155121Z` — 60 raw rows, 53 scored examples, 4 exclusions beyond lag warm-up. Validation `passed_with_warnings` with 0 dropped iterations. See `experiments/results/ramp-up-20261210T155121Z-validation.json`.
  - `2026-12-10T15:52:36.141509+00:00` — missing target.
  - `2026-12-10T15:52:41.142432+00:00` — missing lag.
  - `2026-12-10T15:52:46.138127+00:00` — missing lag.
  - `2026-12-10T15:52:51.138040+00:00` — missing lag.
- spike, `20261210T155634Z` — 74 raw rows, 67 scored examples, 4 exclusions beyond lag warm-up. Validation `passed_with_warnings` with 0 dropped iterations. See `experiments/results/spike-20261210T155634Z-validation.json`.
  - `2026-12-10T15:59:12.815686+00:00` — missing target.
  - `2026-12-10T15:59:17.811946+00:00` — missing lag.
  - `2026-12-10T15:59:22.811434+00:00` — missing lag.
  - `2026-12-10T15:59:27.811713+00:00` — missing lag.
- repeated-burst, `20261210T160256Z` — 76 raw rows, 73 scored examples, 0 exclusions beyond lag warm-up. Validation `passed_with_warnings` with 0 dropped iterations. See `experiments/results/repeated-burst-20261210T160256Z-validation.json`.
- variable, `20261210T160926Z` — 84 raw rows, 77 scored examples, 4 exclusions beyond lag warm-up. Validation `passed_with_warnings` with 0 dropped iterations. See `experiments/results/variable-20261210T160926Z-validation.json`.
  - `2026-12-10T16:14:25.362560+00:00` — missing target.
  - `2026-12-10T16:14:30.362662+00:00` — missing lag.
  - `2026-12-10T16:14:35.362669+00:00` — missing lag.
  - `2026-12-10T16:14:40.362542+00:00` — missing lag.

## Training runs

- ramp-up, `20261210T151108Z` — 53 training examples.
- spike, `20261210T151619Z` — 71 training examples.
- repeated-burst, `20261210T152237Z` — 73 training examples.
- variable, `20261210T152908Z` — 81 training examples.

## Limits

Each profile contributes one later test run on the same local stack. The rolling rate smooths changes and produces strongly overlapping observations. The results describe one-step forecasts with observed lag inputs. Replica readiness, scaling-relevant forecast horizons, and control outcomes remain unmeasured.

- Predictions `experiments/datasets/processed/milestone5-repeat-forecasting-20261210T161700Z-predictions.csv`
- Metrics and fold provenance `experiments/datasets/processed/milestone5-repeat-forecasting-20261210T161700Z-metrics.json`
