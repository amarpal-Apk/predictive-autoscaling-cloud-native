import http from 'k6/http';
import { check } from 'k6';
import { Trend } from 'k6/metrics';

const startEpochMs = new Trend('experiment_first_iteration_epoch_ms');
const endEpochMs = new Trend('experiment_last_iteration_epoch_ms');

export const options = {
  scenarios: {
    sudden_spike: {
      executor: 'ramping-arrival-rate',
      startRate: 5,
      timeUnit: '1s',
      preAllocatedVUs: 10,
      maxVUs: 40,
      stages: [
        { duration: '120s', target: 5 },
        { duration: '5s', target: 25 },
        { duration: '60s', target: 25 },
        { duration: '5s', target: 5 },
        { duration: '120s', target: 5 },
      ],
    },
  },
};

export default function () {
  startEpochMs.add(Date.now());
  const url = `${__ENV.BASE_URL || 'http://host.docker.internal:8080'}/api/test`;
  const response = http.get(url);
  check(response, {
    'status is 200': (result) => result.status === 200,
  });
  endEpochMs.add(Date.now());
}
