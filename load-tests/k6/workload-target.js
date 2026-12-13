import { Gauge } from 'k6/metrics';

// Opt-in collection settings. Keep the historic profiles and route by default.
const timing = new Gauge('workload_start_ms');

export function configured(legacyOptions) {
  const scenario = __ENV.WORKLOAD_SCENARIO;
  const options = scenario ? { scenarios: { workload: JSON.parse(scenario) } } : legacyOptions;
  if (scenario && __ENV.STRICT_SMOKE !== 'true') return options;
  return {
    ...options,
    thresholds: { ...options.thresholds, checks: ['rate==1'], http_req_failed: ['rate==0'] },
  };
}

export function setup() {
  if (__ENV.WORKLOAD_SCENARIO) timing.add(Date.now());
}

export function targetUrl() {
  return (__ENV.BASE_URL || 'http://host.docker.internal:8080') + (__ENV.TARGET_PATH || '/api/test');
}
