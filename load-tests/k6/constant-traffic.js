import http from 'k6/http';
import { check } from 'k6';
import { configured, targetUrl } from './workload-target.js';

export { setup } from './workload-target.js';

export const options = configured({
  scenarios: {
    constant_traffic: {
      executor: 'constant-arrival-rate',
      rate: 5,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 10,
      maxVUs: 20,
    },
  },
});

export default function () {
  const url = targetUrl();
  const res = http.get(url);

  check(res, {
    'status is 200': (r) => r.status === 200,
  });
}
