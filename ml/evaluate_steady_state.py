import csv
import math
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent

DATA_FILE = (
    ROOT / "experiments" / "datasets"
    / "constant-5m-steady-state.csv"
)

OUTPUT_FILE = (
    ROOT / "experiments" / "datasets" / "processed"
    / "constant-5m-steady-state-evaluation.csv"
)

WINDOW = 3
TRAIN_RATIO = 0.70


def mae(actual, predicted):
    return mean(abs(a - p) for a, p in zip(actual, predicted))


def rmse(actual, predicted):
    return math.sqrt(
        mean((a - p) ** 2 for a, p in zip(actual, predicted))
    )


with DATA_FILE.open(newline="", encoding="utf-8") as file:
    rows = [
        {
            "timestamp": row["timestamp_utc"],
            "rps": float(row["request_rate_rps"]),
        }
        for row in csv.DictReader(file)
        if row["request_rate_rps"].strip()
    ]

rows.sort(key=lambda row: row["timestamp"])

split = int(len(rows) * TRAIN_RATIO)
actual = []
previous_predictions = []
moving_predictions = []

for i in range(max(split, WINDOW), len(rows)):
    history = [rows[j]["rps"] for j in range(i - WINDOW, i)]
    actual.append(rows[i]["rps"])
    previous_predictions.append(history[-1])
    moving_predictions.append(mean(history))

results = []

for model, predictions in [
    ("previous_sample", previous_predictions),
    ("moving_average_3", moving_predictions),
]:
    results.append({
        "experiment": "constant-5m-steady-state",
        "model": model,
        "total_samples": len(rows),
        "train_samples": split,
        "test_samples": len(actual),
        "mae_rps": round(mae(actual, predictions), 6),
        "rmse_rps": round(rmse(actual, predictions), 6),
    })

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

print("Steady-state baseline evaluation")
print("=" * 65)
print(f"Total samples: {len(rows)}")
print(f"Training samples: {split}")
print(f"Testing samples: {len(actual)}")

for row in results:
    print(
        f"{row['model']:18} | "
        f"MAE={row['mae_rps']:.6f} RPS | "
        f"RMSE={row['rmse_rps']:.6f} RPS"
    )

print(f"\nResults saved to: {OUTPUT_FILE}")
