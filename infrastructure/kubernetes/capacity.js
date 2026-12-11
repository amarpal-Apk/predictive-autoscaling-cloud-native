import { check } from 'k6';
import http from 'k6/http';

const rate = Number(__ENV.RATE);
const seconds = Number(__ENV.SECONDS);
const path = __ENV.TEST_PATH;

if (!Number.isInteger(rate) || rate <= 0 || !Number.isInteger(seconds) || seconds <= 0) {
  throw new Error('RATE and SECONDS must be positive integers');
}
if (!/^\/api\/(test|orders\/[0-9]+)$/.test(path)) {
  throw new Error('TEST_PATH must identify a test endpoint or seeded order');
}

export const options = {
  discardResponseBodies: true,
  scenarios: {
    capacity: {
      executor: 'constant-arrival-rate',
      rate,
      timeUnit: '1s',
      duration: `${seconds}s`,
      preAllocatedVUs: Math.min(160, Math.max(40, Math.ceil(rate / 10))),
      maxVUs: 300,
      gracefulStop: '3s',
    },
  },
  summaryTrendStats: ['avg', 'med', 'p(95)', 'p(99)', 'max'],
};

http.setResponseCallback(http.expectedStatuses(200));

export default function () {
  const response = http.get(`http://order-service:8080${path}`, {
    redirects: 0,
    timeout: '2s',
  });
  check(response, { 'status is 200': (result) => result.status === 200 });
}

export function handleSummary(data) {
  return { stdout: JSON.stringify({ rate, seconds, path, metrics: data.metrics }) + '\n' };
}
