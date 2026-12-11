# Lightweight hello workload forecast

The model predicts offered request rate 30 seconds ahead from six consecutive five-second observations of Prometheus-measured service throughput. Features are current RPS, one- and three-sample lags, the six-sample mean, and the change across the window in RPS per second. The observed history is never drawn across run boundaries. The future label comes from the controlled k6 schedule. If the service saturates, measured throughput may fall below incoming demand and observed throughput alone cannot recover the hidden demand.

Only validated `/api/hello` traces with the expected time grid and one replica are accepted. CPU, JVM and container memory, latency and drops stay in the source datasets for analysis. The runtime uses request-rate features alone. The prior legacy experiments and models remain historical evidence.

## Train and check remotely

Use Python 3.12 and the training-only requirements. Provide the versioned directory containing independent batches, each with its configuration, four CSVs, and per-workload validation manifests. Create a new output directory and unique version for each run.

```bash
python3 -m pip install -r ml/training/requirements.txt
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s ml/training -v
version=$(date -u +%Y%m%dT%H%M%SZ)
python3 -m ml.training.train_hello_linear \
  --dataset-root experiments/datasets/hello/v1 \
  --output "experiments/results/hello-linear-$version" --version "$version"
```

The last sorted independent batch is reserved for testing by default. `--test-batch` sets an explicit holdout. Both modes keep every workload run in one partition. The scaler and Linear Regression are fitted on training rows alone. Persistence and Moving Average are fixed baselines using the latest value and the six-value mean. All models score the same withheld timestamps. R² is left undefined for constant targets.

## Runtime

The JSON bundle includes a version and feature order, scaling means and scales, coefficients, intercept, sampling interval and forecast horizon. The exporter round-trips the exact JSON and checks every held-out prediction against scikit-learn within numerical tolerance. Inference uses the Python standard library:

```bash
python3 -S -m ml.forecast_runtime path/to/model.json 14 15 15 16 17 17
```

The arguments are the six most recent observed service rates, oldest first. Validate sampling and freshness before making scaling decisions. Runtime installation does not require NumPy, Pandas or scikit-learn.

## Recorded Cloud result

Version `20261211T111143Z` used the validated [hello collection run](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48767369134). The versioned CSVs and validation manifests are reviewed separately in [dataset PR #9](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/pull/9). Batch `48767369134-1-b1` supplied 100 training examples and `48767369134-1-b2` supplied 100 test examples. The complete test batch was held out before preprocessing or fitting.

| Model | MAE (RPS) | RMSE (RPS) | R² |
| --- | ---: | ---: | ---: |
| Persistence | 12.439 | 20.617 | -0.768 |
| Moving Average | 11.200 | 17.619 | -0.292 |
| Linear Regression | 11.533 | 15.000 | 0.064 |

Linear Regression had the lowest RMSE, while Moving Average had lower MAE. The weak held-out R² and a single independent batch limit claims about generalization. Collect more independent runs with varied phase timing and demand before relying on these forecasts for autoscaling, especially when offered demand exceeds throughput.

The [model](../experiments/results/hello-linear-20261211T111143Z/model.json), [metrics](../experiments/results/hello-linear-20261211T111143Z/metrics.json), [prediction graph](../experiments/results/hello-linear-20261211T111143Z/actual-vs-predicted.png), [prediction CSV](../experiments/results/hello-linear-20261211T111143Z/predictions.csv), and [comparison report](../experiments/results/hello-linear-20261211T111143Z/comparison.md) were produced on Codex Cloud. All 13 Python tests passed. A fresh output directory reproduced the five files byte-for-byte on the same machine, and Python with third-party site packages disabled loaded the JSON and produced a forecast.
