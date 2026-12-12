# Hosted integration retest

The [revised reactive HPA suite](https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/actions/runs/48965737172/job/150605071193) passed on this hosted Kind run. The reactive directory contains aggregate utilization, raw replica samples, quiet/high/recovery k6 logs, and the observed operating mode receipts.

The same workflow run used an earlier generator configuration in its separate predictive regression job. That regression recorded four dropped starts and zero failed HTTP requests. The failure log is preserved alongside the reactive evidence. The release keeps the zero-drop gate and provisions more VUs for the regression's high-rate stage within the same k6 container limits.
