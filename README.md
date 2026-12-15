# Pulse SRE — Payment Telemetry Service & Observability Stack

[![Pulse SRE CI](https://github.com/arizki787/pulse-sre/actions/workflows/ci.yml/badge.svg)](https://github.com/arizki787/pulse-sre/actions/workflows/ci.yml)

An end-to-end Site Reliability Engineering (SRE) lab wrapping a containerized **FastAPI payment-telemetry service** with **Prometheus**, **Grafana**, **SLO alert rules**, **k6 load testing**, **Bash deployment/rollback automation**, **GitHub Actions CI**, and an **incident-response runbook**.

## Key SRE Capabilities Demonstrated
- **Golden Signals Instrumentation:** Custom Prometheus `/metrics` endpoint tracking request rate, HTTP status codes, latency histograms (`p95`/`p99`), transaction outcomes, and service readiness (`app_ready_state`).
- **SLO-Based Alerting:** Prometheus alert rules enforcing availability (`ServiceDown`), error budget (`HighErrorRate` > 1%), and latency (`HighP95Latency` > 300ms).
- **Automated Observability Provisioning:** Pre-configured Grafana datasource and Golden Signals dashboard (`monitoring/grafana/`) ready on `docker compose up`.
- **Load Testing Against SLOs:** `k6` script (`loadtest/k6_smoke_and_load.js`) with hard pass/fail thresholds aligned to production SLOs.
- **Chaos Drills & Incident Runbook:** Built-in `/admin/chaos` fault-injection endpoint (latency spikes, 5xx errors, readiness degradation) paired with [`RUNBOOK.md`](RUNBOOK.md).
- **Deployment Validation & Rollback:** Bash automation (`scripts/deploy_check.sh`) verifying `/healthz`, `/readyz`, `/metrics`, and Prometheus target health with automatic rollback on failure.
- **CI Pipeline:** GitHub Actions workflow (`.github/workflows/ci.yml`) running `pytest`, `shellcheck`, Docker image builds, and live container smoke tests.

## Architecture

```mermaid
flowchart LR
  K6["k6 Load Test"] -->|HTTP traffic| APP["FastAPI App (:8000)<br/>/healthz /readyz /metrics"]
  APP -->|scrapes /metrics every 5s| PROM["Prometheus (:9090)<br/>SLO Alert Rules"]
  PROM -->|PromQL| GRAF["Grafana (:3000)<br/>Golden Signals Dashboard"]
  SH["deploy_check.sh"] -->|validates & rolls back| APP
```

## Dashboard Preview

![Pulse SRE Grafana Golden Signals Dashboard](docs/grafana-dashboard.png)

## Service Level Objectives (SLOs)
| Indicator (SLI) | Target (SLO) | Prometheus Alert Rule |
|---|---|---|
| Availability (`up`) | `up == 1` | `ServiceDown` (`up == 0` for 15s) |
| HTTP 5xx Error Ratio | `< 1.0%` | `HighErrorRate` (`> 0.01` over 1m for 30s) |
| p95 Request Latency | `< 300ms` | `HighP95Latency` (`> 0.3s` over 1m for 30s) |

## Verified Load Test & Chaos Drill Results

| Test / Drill | Configuration | Observed Result | SLO Status |
|---|---|---|---|
| **k6 Load Test** | 25 max VUs, 60s ramp (`3,663` iterations) | `7,326` requests (`124.81 req/s`), `p95 = 11.56ms`, `0.00%` failed | **PASSED** (`p95 < 300ms`, `rate < 1%`) |
| **Chaos Fault Injection** | `error_rate=0.25`, `extra_latency_ms=400` (`40` reqs) | `29` succeeded, `11` failed (`27.5%` 5xx); `HighErrorRate` & `HighP95Latency` triggered | **ALERTED** (`pending` in Prometheus) |
| **Recovery Check** | Reset `/admin/chaos` to healthy defaults | `/readyz` returned `HTTP 200` | **RECOVERED** |

## Quick Start

1. **Start the full stack:**
   ```bash
   docker compose up -d --build
   ```
   - App API & Swagger: `http://localhost:8000/docs`
   - Prometheus & Alerts: `http://localhost:9090/alerts`
   - Grafana (`admin` / `admin`): `http://localhost:3000` (auto-provisioned under **SRE → Pulse SRE — Golden Signals & SLOs**)

2. **Run the k6 load test (verifies SLO thresholds):**
   ```bash
   docker run --rm --network host -i grafana/k6 run - < loadtest/k6_smoke_and_load.js
   ```
   *(On Windows Docker Desktop, pass `-e BASE_URL=http://host.docker.internal:8000` instead of `--network host`.)*

3. **Trigger a chaos drill (simulate an SLO breach):**
   ```bash
   curl -X POST http://localhost:8000/admin/chaos \
     -H "Content-Type: application/json" \
     -d '{"ready": true, "error_rate": 0.25, "extra_latency_ms": 400}'
   ```
   Watch `HighErrorRate` and `HighP95Latency` trigger in Prometheus/Grafana, then follow [`RUNBOOK.md`](RUNBOOK.md) to remediate.

4. **Run deployment validation & automated rollback check:**
   ```bash
   bash scripts/deploy_check.sh latest stable
   ```

## Local Tests
```bash
cd app
pip install -r requirements.txt
pytest -v
```
