# Live Linear Regression model evaluation

The deployed 30-second model was evaluated without refitting across the 24 closed-loop and fixed trials. Persistence uses the last observed rate at the same forecast issue time. Each comparison uses identical target rows for both models. The live throughput target uses the actual Prometheus-backed rate at the exact target timestamp. The offered-demand target uses the preceding five seconds of the configured k6 schedule, matching the training label. The rates can diverge when a pod is starting, when the telemetry window smooths a change, or when the service saturates. [Training methodology](../HELLO_LINEAR_FORECAST.md)

Each cell lists MAE / RMSE, in requests per second. Values pool scored timestamps by workload across both blocks and all three modes. Time-series points within a run are correlated.

| Workload | Observed pairs | Linear vs observed | Persistence vs observed | Offered pairs | Linear vs offered | Persistence vs offered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Constant | 150 | 3.61 / 5.28 | 4.87 / 11.24 | 150 | 3.02 / 3.63 | 6.06 / 13.01 |
| Ramp-up | 135 | 57.08 / 64.42 | 24.58 / 29.64 | 137 | 61.74 / 68.67 | 29.42 / 34.55 |
| Spike | 133 | 50.50 / 59.90 | 49.84 / 76.75 | 144 | 52.91 / 62.49 | 56.63 / 84.04 |
| Periodic | 124 | 58.78 / 68.36 | 94.94 / 105.51 | 136 | 59.60 / 68.70 | 106.62 / 113.39 |
| All | 542 | 41.05 / 54.69 | 41.42 / 65.16 | 567 | 43.45 / 57.16 | 48.67 / 72.19 |

The model reduced pooled RMSE against both references, but persistence had less than half the model's MAE on ramp-up. On spikes, the model's observed-rate RMSE was lower while its MAE was slightly higher. A lower pooled error does not establish timely threshold crossings. The controller's first scale-up in every dynamic trial came from the current-rate guard after offered demand passed 70 RPS.

Observed-target scoring covered 542 of 768 possible five-second slots (70.6%). Missing forecast or actual values were excluded. Missingness may cluster around replica changes and data warm-up, so reported errors describe the available pairs. Offered-target comparisons do not require a usable throughput observation at the target. The abrupt transition is difficult to predict from recent demand alone, and 140 RPS exceeds the peak used in the training traces. [Forecast data](../../experiments/evaluation/20261212T094046Z-48958992647/forecasts.csv) · [Target-aligned graphs](../../experiments/evaluation/20261212T094046Z-48958992647/workload.png)
