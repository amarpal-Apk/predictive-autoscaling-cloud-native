# Milestone 5 exploratory forecasting

Evaluation run `20261210T154003Z`.

Forecast the next observation of the Prometheus one-minute rolling API request rate at a nominal five-second horizon. Each fold trains on three complete workload runs and holds the fourth out. Test forecasts use observed prior samples within the held-out run. The three-lag ridge model uses the fixed Milestone 4 alpha of 1e-6 and clips negative predictions to zero. Persistence uses the last observation, and the moving-average baseline uses the last three. All methods are scored on the same timestamps.

| Held-out run | Scored rows | Persistence MAE / RMSE | Moving average MAE / RMSE | Ridge MAE / RMSE |
| --- | ---: | ---: | ---: | ---: |
| ramp-up | 53 | 0.6073 / 0.7700 | 1.1484 / 1.4561 | 0.1554 / 0.2565 |
| spike | 71 | 0.6870 / 1.0101 | 1.3639 / 1.9701 | 0.1901 / 0.2994 |
| repeated-burst | 73 | 0.5761 / 0.8652 | 1.1343 / 1.5384 | 0.3962 / 0.6322 |
| variable | 81 | 0.4354 / 0.5067 | 0.8569 / 0.9939 | 0.1027 / 0.1302 |
| Pooled | 278 | 0.5694 / 0.8031 | 1.1148 / 1.5182 | 0.2121 / 0.3812 |

All errors are in RPS. Ridge had the lowest pooled MAE. Ridge had the lowest pooled RMSE. Pooled metrics weight each eligible test timestamp equally.

## Coverage and missing data

The first three observations of each run are used only as lag history. Examples with a missing target, missing lag, or an irregular interval within the four-row window are omitted. Original timestamps and raw values are preserved.

- ramp-up, `20261210T151108Z` — 60 raw rows, 53 scored examples, 4 exclusions beyond lag warm-up. Input `experiments/datasets/ramp-up-20261210T151108Z-traffic.csv`.
  - `2026-12-10T15:12:17.063080+00:00` — missing target.
  - `2026-12-10T15:12:22.063271+00:00` — missing lag.
  - `2026-12-10T15:12:27.063047+00:00` — missing lag.
  - `2026-12-10T15:12:32.062918+00:00` — missing lag.
- spike, `20261210T151619Z` — 74 raw rows, 71 scored examples, 0 exclusions beyond lag warm-up. Input `experiments/datasets/spike-20261210T151619Z-traffic.csv`.
- repeated-burst, `20261210T152237Z` — 76 raw rows, 73 scored examples, 0 exclusions beyond lag warm-up. Input `experiments/datasets/repeated-burst-20261210T152237Z-traffic.csv`.
- variable, `20261210T152908Z` — 84 raw rows, 81 scored examples, 0 exclusions beyond lag warm-up. Input `experiments/datasets/variable-20261210T152908Z-traffic.csv`.

## Limits

Each profile has one run and passed validation with warnings. Dropped iterations affected delivered load. The rolling rate smooths changes and produces strongly overlapping observations. This retrospective cross-workload evaluation can train on runs collected after a held-out run. The results describe one-step forecasts with observed lag inputs. Replica readiness, control outcomes, and performance on independent repeat runs remain unmeasured.

- Predictions `experiments/datasets/processed/milestone5-forecasting-20261210T154003Z-predictions.csv`
- Metrics and fold provenance `experiments/datasets/processed/milestone5-forecasting-20261210T154003Z-metrics.json`
