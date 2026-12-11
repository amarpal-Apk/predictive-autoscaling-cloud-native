import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    hello: {
      executor: 'constant-arrival-rate',
      rate: Number(__ENV.OFFERED_RPS),
      timeUnit: '1s',
      duration: __ENV.STAGE_DURATION,
      preAllocatedVUs: 25,
      maxVUs: 50,
      gracefulStop: '5s',
    },
  },
  summaryTrendStats: ['avg', 'p(95)'],
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/api/hello', { timeout: '3s' });
  check(response, {
    'hello returns HTTP 200 and exact body': r => r.status === 200 && r.body === 'Hello World!',
  });
}
