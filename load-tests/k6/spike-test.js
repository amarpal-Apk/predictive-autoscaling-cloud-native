import http from 'k6/http';
import { check } from 'k6';
import { configured, targetUrl } from './workload-target.js';

export { setup } from './workload-target.js';

export const options = configured({
  scenarios: {
    spike_test: {
      executor: 'ramping-arrival-rate',
      startRate: 5,
      timeUnit: '1s',
      preAllocatedVUs: 15,
      maxVUs: 30,
      stages: [
        { duration: '30s', target: 5 },
        { duration: '10s', target: 25 },
        { duration: '30s', target: 25 },
        { duration: '10s', target: 5 },
        { duration: '30s', target: 5 },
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
