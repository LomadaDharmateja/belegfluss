// Steady traffic while a release rolls out (M8, ADR-0036): the web page and the API's health
// check, at a fixed rate. Any failed request fails the run, so a green run means zero downtime.
// Run by aks.yml: k6 run -e BASE=https://<host> -e DURATION=4m scripts/aks/load/steady.js
import http from "k6/http";
import { check } from "k6";

const BASE = __ENV.BASE;

export const options = {
  discardResponseBodies: true,
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: Number(__ENV.RATE || 20), // iterations per second, two requests each
      timeUnit: "1s",
      duration: __ENV.DURATION || "4m",
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
  },
  thresholds: { http_req_failed: ["rate==0"] },
  summaryTrendStats: ["avg", "med", "p(95)", "p(99)", "max"],
};

export default function () {
  check(http.get(`${BASE}/`, { tags: { name: "web" } }), { "web 200": (r) => r.status === 200 });
  check(http.get(`${BASE}/api/health`, { tags: { name: "api" } }), { "api 200": (r) => r.status === 200 });
}

export function handleSummary(data) {
  return { "summary.json": JSON.stringify(data, null, 2) };
}
