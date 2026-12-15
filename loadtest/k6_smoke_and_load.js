import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "15s", target: 10 },
    { duration: "30s", target: 25 },
    { duration: "15s", target: 0 },
  ],
  thresholds: {
    // Matches Prometheus SLOs: p95 < 300ms and error rate < 1%
    http_req_duration: ["p(95)<300"],
    http_req_failed: ["rate<0.01"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";

export default function () {
  const payload = JSON.stringify({
    user_id: `usr_${__VU}_${__ITER}`,
    amount: 75000,
    currency: "IDR",
  });

  const params = {
    headers: { "Content-Type": "application/json" },
  };

  const postRes = http.post(`${BASE_URL}/api/v1/transactions`, payload, params);
  check(postRes, {
    "transaction created (201)": (r) => r.status === 201,
  });

  if (postRes.status === 201) {
    const id = postRes.json("id");
    const getRes = http.get(`${BASE_URL}/api/v1/transactions/${id}`);
    check(getRes, {
      "transaction fetched (200)": (r) => r.status === 200,
    });
  }

  sleep(0.2);
}
