# Initial connection-per-request qualification

These are the 70 RPS candidate qualification results from hosted run [48958493166](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48958493166). Each receipt comes from the final lightweight Kind workload with connection reuse disabled. This differs from the archived calibration transport. Drops and latency in this run informed the decision to repeat with connection reuse, and policy trials from this transport are excluded from the matched analysis.

One runner (spike block 1) passed calibration and completed the three policies. The other seven had one to 129 dropped iterations. One also recorded 822.14 ms P95. The full spike block remains in its hosted artifact. Its transport differs from the final study.
