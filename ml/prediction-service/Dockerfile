FROM python:3.12-alpine@sha256:bc21b0346f531d55bcf3759f1f03df668fa0f0ba6bb1f5fa50f395f9dd680ea7
RUN printf '%s\n' 'pip==26.2 --hash=sha256:931c303696af6fa3417112103b1cad26890e5a07eccb5b99783700e33f2b8aad' \
    | python -m pip install --disable-pip-version-check --no-cache-dir --no-deps --require-hashes -r /dev/stdin
WORKDIR /app
RUN mkdir -m 0755 ml
COPY --chmod=0444 ml/forecast_runtime.py ml/prediction_service.py ml/autoscaling.py ml/dashboard_telemetry.py ml/autoscaling_dashboard.* ./ml/
COPY --chmod=0444 experiments/results/hello-linear-20261211T111143Z/model.json ./model.json
ENV MODEL_PATH=/app/model.json PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8090
CMD ["python", "-B", "-m", "ml.prediction_service"]
