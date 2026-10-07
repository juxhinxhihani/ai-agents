// Load test: realistic traffic shape. Run in CI (nightly / before release) against staging, never production.
import http from 'k6/http';
import { check, sleep, group } from 'k6';
import { BASE_URL, thresholds, tags } from './lib/config.js';

export const options = {
  scenarios: {
    ramp: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '2m', target: 50 },   // ramp up
        { duration: '5m', target: 50 },   // steady
        { duration: '2m', target: 150 },  // peak
        { duration: '1m', target: 0 },    // ramp down
      ],
    },
  },
  thresholds, tags,
};

export default function () {
  group('browse', () => {
    const res = http.get(`${BASE_URL}/`, { tags: { name: 'home' } });
    check(res, { '2xx': (r) => r.status >= 200 && r.status < 300 });
  });
  sleep(Math.random() * 2 + 1);
}
