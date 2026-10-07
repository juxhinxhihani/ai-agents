// Smoke test: tiny load, runs in the pre-commit gate (≈15s). Proves the endpoints work and are fast.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { BASE_URL, thresholds, tags } from './lib/config.js';

export const options = { vus: 2, duration: '15s', thresholds, tags };

export default function () {
  // TODO(agent): add the critical endpoints touched by this project
  const res = http.get(`${BASE_URL}/`, { tags: { name: 'home' } });
  check(res, { 'status is 2xx': (r) => r.status >= 200 && r.status < 300 });
  sleep(1);
}
