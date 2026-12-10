// Rising traffic for the autoscaling demo (M8, ADR-0036): more and more page views and API calls,
// a plateau, then nothing. The HPA adds copies of web and api; when they no longer fit on one node,
// the cluster autoscaler adds a second. aks.yml records what scaled and when.
// Run by aks.yml: k6 run -e BASE=https://<host> scripts/aks/load/ramp.js
import http from "k6/http";
import { check } from "k6";

const BASE = __ENV.BASE;
const PEAK = Number(__ENV.PEAK || 150); // iterations per second at the plateau

export const options = {
  discardResponseBodies: true,
  scenarios: {
    ramp: {
      executor: "ramping-arrival-rate",
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: 50,
      maxVUs: 400,
      stages: [
        { target: PEAK, duration: "4m" },
        { target: PEAK, duration: "6m" },
        { target: 0, duration: "1m" },
      ],
    },
  },
  // Overload may cost a few requests; more than 1 % fails the run.
  thresholds: { http_req_failed: ["rate<0.01"] },
  summaryTrendStats: ["avg", "med", "p(95)", "p(99)", "max"],
};

export default function () {
  check(http.get(`${BASE}/`, { tags: { name: "web" } }), { "web 200": (r) => r.status === 200 });
  check(http.get(`${BASE}/api/health`, { tags: { name: "api" } }), { "api 200": (r) => r.status === 200 });
}

export function handleSummary(data) {
  return { "summary.json": JSON.stringify(data, null, 2) };
}
