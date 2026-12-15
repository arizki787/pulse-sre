# Incident Response Runbook — Pulse SRE

## Service Level Objectives (SLOs)
| Indicator (SLI) | Target (SLO) | Alert Rule |
|---|---|---|
| Availability (`up`) | 99.9% | `ServiceDown` (`up == 0` for 15s) |
| HTTP 5xx Error Ratio | < 1.0% | `HighErrorRate` (`> 0.01` over 1m for 30s) |
| p95 Request Latency | < 300ms | `HighP95Latency` (`> 0.3s` over 1m for 30s) |

---

## 1. `ServiceDown` (Severity: Critical)
**Symptom:** `up{job="pulse-sre-app"} == 0` in Prometheus; Grafana stat shows `DOWN`.

**Triage:**
```bash
docker compose ps
docker logs --tail 100 pulse-sre-app
curl -i http://127.0.0.1:8000/healthz
```

**Mitigation:**
1. Restart the container if crashed: `docker compose restart app`.
2. If failure occurred immediately after a deploy, roll back using `./scripts/deploy_check.sh <previous-tag>`.

---

## 2. `HighErrorRate` (Severity: Critical)
**Symptom:** 5xx error ratio exceeds 1% over 1 minute.

**Triage:**
1. Check recent logs for unhandled exceptions or upstream timeouts:
   ```bash
   docker logs --tail 200 pulse-sre-app | grep -E "500|ERROR|timeout"
   ```
2. Verify readiness state and active chaos/feature flags:
   ```bash
   curl -s http://127.0.0.1:8000/readyz
   ```

**Mitigation:**
1. If triggered by a bad release, roll back immediately:
   ```bash
   APP_TAG=stable docker compose up -d app
   ```
2. If triggered during a chaos drill, reset chaos config:
   ```bash
   curl -X POST http://127.0.0.1:8000/admin/chaos \
     -H "Content-Type: application/json" \
     -d '{"ready": true, "error_rate": 0.0, "extra_latency_ms": 0}'
   ```

---

## 3. `HighP95Latency` (Severity: Warning)
**Symptom:** p95 latency > 300ms for 30 seconds.

**Triage:**
1. Inspect Grafana **p95 Latency** panel or query Prometheus:
   ```promql
   histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{job="pulse-sre-app"}[1m])) by (le, path))
   ```
2. Identify whether latency is isolated to `/api/v1/transactions` or global.

**Mitigation:**
1. Check container CPU/memory saturation (`docker stats --no-stream`).
2. Reset injected latency if in a drill, or roll back recent changes if caused by a regression.
