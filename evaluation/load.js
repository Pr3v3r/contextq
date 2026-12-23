// Internal retrieval only. The service token is passed through the process environment.
import http from "k6/http";
import { check } from "k6";

export const options = {
  vus: Number(__ENV.CLIENTS),
  duration: "6s",
  summaryTrendStats: ["avg", "min", "med", "max", "p(95)", "p(99)"],
  thresholds: { checks: ["rate>0.99"] },
};
export default function () {
  const suffix =
    __ENV.MODE === "unique" ? " " + __ENV.RUN + "-" + __VU + "-" + __ITER : "";
  const r = http.post(
    "http://api:8000/query",
    JSON.stringify({
      document_id: __ENV.DOCUMENT,
      question: "Where is the library book drop?" + suffix,
    }),
    {
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + __ENV.SERVICE_TOKEN,
        "X-Owner": "local-demo",
      },
    },
  );
  check(r, {
    "five ranked passages": (res) =>
      res.status === 200 && res.json("chunks").length === 5,
  });
}
export function handleSummary(data) {
  return {
    stdout: JSON.stringify({
      metrics: data.metrics,
      duration_ms: data.state.testRunDurationMs,
    }),
  };
}
