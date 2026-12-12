FROM python:3.12-alpine
WORKDIR /app
RUN mkdir -m 0755 ml
COPY --chmod=0444 ml/forecast_runtime.py ml/prediction_service.py ml/autoscaling.py ml/dashboard_telemetry.py ml/autoscaling_dashboard.* ./ml/
COPY --chmod=0444 experiments/results/hello-linear-20261211T111143Z/model.json ./model.json
ENV MODEL_PATH=/app/model.json PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8090
CMD ["python", "-B", "-m", "ml.prediction_service"]
