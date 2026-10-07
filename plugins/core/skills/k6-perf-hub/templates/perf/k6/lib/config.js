// Shared settings for every k6 script in this repo.
export const BASE_URL = __ENV.BASE_URL || 'http://localhost:3000';
export const PROJECT = __ENV.PROJECT || 'unknown-project';

// Default SLOs — tune per project. Breaching any threshold fails the run (exit code 99).
export const thresholds = {
  http_req_failed: ['rate<0.01'],                    // < 1% errors
  http_req_duration: ['p(95)<500', 'p(99)<1500'],    // ms
  checks: ['rate>0.99'],
};
export const tags = { project: PROJECT };
