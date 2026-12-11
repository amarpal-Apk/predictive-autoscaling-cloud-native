# Held-out hello workload comparison

Test batch: `48767369134-1-b2`.

| Model | MAE (RPS) | RMSE (RPS) | R² |
| --- | ---: | ---: | ---: |
| persistence | 12.439 | 20.617 | -0.768 |
| moving_average | 11.200 | 17.619 | -0.292 |
| linear_regression | 11.533 | 15.000 | 0.064 |

Inputs are historical measured service throughput. Labels are controlled offered rates 30 seconds ahead.
The holdout is one independent batch. Saturated throughput cannot identify unseen excess demand.
