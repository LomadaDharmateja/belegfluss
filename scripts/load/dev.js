// Load test of dev's public surface (M9b), with the targets stated before the first run:
// 30 iterations a second for 5 minutes after a 1-minute warm-up, each a web page, the API's health
// check and an API call without sign-in (401, so the token check runs). About 90 requests a second.
//   web p95 < 1000 ms, API p95 < 400 ms, failed requests < 0.1 %
// Not covered: uploads and signed-in reads. They need a signed-in user, and sign-in uses email
// one-time codes that a script can't receive (docs/milestones/M9b.md).
// Run by .github/workflows/load.yml: k6 run -e WEB=<url> -e API=<url> scripts/load/dev.js
import http from "k6/http";
import { check } from "k6";

const WEB = __ENV.WEB;
const API = __ENV.API;

export const options = {
  discardResponseBodies: true,
  scenarios: {
    warm_up: { executor: "constant-arrival-rate", rate: 5, timeUnit: "1s", duration: "1m", preAllocatedVUs: 10, maxVUs: 50, tags: { phase: "warm_up" } },
    steady: { executor: "constant-arrival-rate", rate: 30, timeUnit: "1s", duration: "5m", startTime: "1m", preAllocatedVUs: 60, maxVUs: 300, tags: { phase: "steady" } },
  },
  thresholds: {
    "http_req_duration{phase:steady,name:web}": ["p(95)<1000"],
    "http_req_duration{phase:steady,name:api}": ["p(95)<400"],
    "http_req_failed{phase:steady}": ["rate<0.001"],
  },
  summaryTrendStats: ["avg", "med", "p(95)", "p(99)", "max"],
};

// 401 is the expected answer without sign-in, not a failure.
const signInRefused = http.expectedStatuses(401);

export default function () {
  check(http.get(`${WEB}/`, { tags: { name: "web" } }), { "web 200": (r) => r.status === 200 });
  check(http.get(`${API}/health`, { tags: { name: "api" } }), { "api 200": (r) => r.status === 200 });
  check(http.get(`${API}/me`, { tags: { name: "api" }, responseCallback: signInRefused }), {
    "api 401": (r) => r.status === 401,
  });
}

export function handleSummary(data) {
  return { "summary.json": JSON.stringify(data, null, 2) };
}
