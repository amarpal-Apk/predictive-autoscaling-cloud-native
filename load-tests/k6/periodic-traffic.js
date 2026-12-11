import http from 'k6/http';
import { check } from 'k6';
import { configured, targetUrl } from './workload-target.js';

export { setup } from './workload-target.js';

export const options = configured({
  scenarios: {
    periodic_traffic: {
      executor: 'ramping-arrival-rate',
      startRate: 3,
      timeUnit: '1s',
      preAllocatedVUs: 10,
      maxVUs: 25,
      stages: [
        { duration: '30s', target: 3 },
        { duration: '30s', target: 15 },
        { duration: '30s', target: 3 },
        { duration: '30s', target: 15 },
        { duration: '30s', target: 3 },
        { duration: '30s', target: 15 },
      ],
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
