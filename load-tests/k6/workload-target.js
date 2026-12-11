import { Gauge } from 'k6/metrics';

// Opt-in collection settings. Keep the historic profiles and route by default.
const timing = new Gauge('workload_start_ms');

export function configured(legacyOptions) {
  if (!__ENV.WORKLOAD_SCENARIO) return legacyOptions;
  return { scenarios: { workload: JSON.parse(__ENV.WORKLOAD_SCENARIO) } };
}

export function setup() {
  if (__ENV.WORKLOAD_SCENARIO) timing.add(Date.now());
}

export function targetUrl() {
  return (__ENV.BASE_URL || 'http://host.docker.internal:8080') + (__ENV.TARGET_PATH || '/api/test');
}
