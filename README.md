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

## Observability Stack & Dashboard Preview

### Before Chaos (Healthy Baseline)

**Grafana — Golden Signals & SLOs (`0%` 5xx, `p95` ~`10ms–22ms`):**
![Grafana Healthy Baseline](docs/grafana-healthy.png)

**Prometheus — SLO Alert Rules (`Inactive (3)`, `Pending (0)`, `Firing (0)`):**
![Prometheus Healthy Alerts](docs/prometheus-healthy.png)

### During Chaos (SLO Breach & Firing Alerts)

**Grafana — Golden Signals & SLOs (`5xx ratio` ~`15%–18%`, `p95` ~`485ms`):**
![Grafana Chaos SLO Breach](docs/grafana-chaos.png)

**Prometheus — SLO Alert Rules (`HighErrorRate` & `HighP95Latency` `FIRING`):**
![Prometheus Firing Alerts](docs/prometheus-chaos.png)

### What's Monitored
- **Grafana (`monitoring/grafana/dashboards/sre-golden-signals.json`):** 5 auto-provisioned panels — **Service Availability (`up`)**, **Readiness State (`app_ready_state`)**, **Request Rate (RPS)** by HTTP status, **5xx Error Ratio (SLO < 1%)**, and **p95 Latency (SLO < 300ms)**.
- **Prometheus (`monitoring/prometheus/prometheus.yml` & `alert_rules.yml`):** Scrapes `app:8000/metrics` every 5s and evaluates 3 SLO alert rules (`ServiceDown`, `HighErrorRate`, `HighP95Latency`). Inspect live scrape health at `http://localhost:9090/targets` and alert states at `http://localhost:9090/alerts`.

## Before vs. During Chaos — Verified Comparison

Both runs executed the exact same `loadtest/k6_smoke_and_load.js` workload (`60s` ramp up to `25` max VUs):

| Metric / Check | Before Chaos (Healthy Baseline) | During Chaos (`error_rate=0.25`, `extra_latency_ms=400`) |
|---|---|---|
| **k6 Iterations / Requests** | `3,562` iterations / `7,124` requests | `1,274` iterations / `2,216` requests |
| **Throughput (RPS)** | `123.46 req/s` | `38.60 req/s` |
| **HTTP Request Failed (SLO `< 1%`)** | `0.00%` (`0 / 7,124` — **PASS**) | `14.98%` (`332 / 2,216` — **FAIL**) |
| **p95 Latency (SLO `< 300ms`)** | `21.67ms` (**PASS**) | `412.80ms` (**FAIL**) |
| **k6 Thresholds** | **PASSED** (`exit code 0`) | **CROSSED** (`exit code 1`) |
| **Prometheus Alerts** | `inactive (3)`, `pending (0)`, `firing (0)` | `firing (2)` — `HighErrorRate` & `HighP95Latency` **FIRING** |

## Service Level Objectives (SLOs)
| Indicator (SLI) | Target (SLO) | Prometheus Alert Rule |
|---|---|---|
| Availability (`up`) | `up == 1` | `ServiceDown` (`up == 0` for 15s) |
| HTTP 5xx Error Ratio | `< 1.0%` | `HighErrorRate` (`> 0.01` over 1m for 30s) |
| p95 Request Latency | `< 300ms` | `HighP95Latency` (`> 0.3s` over 1m for 30s) |

## Quick Start

1. **Start the full stack:**
   ```bash
   docker compose up -d --build
   ```
   - App API & Swagger: `http://localhost:8000/docs`
   - Prometheus Targets & Alerts: `http://localhost:9090/targets` and `http://localhost:9090/alerts`
   - Grafana (`admin` / `admin`): `http://localhost:3000` (auto-provisioned under **SRE → Pulse SRE — Golden Signals & SLOs**)

2. **Run the k6 load test (verifies SLO thresholds):**

   **Linux / macOS:**
   ```bash
   docker run --rm --network host -i grafana/k6 run - < loadtest/k6_smoke_and_load.js
   ```

   **Windows (PowerShell):**
   ```powershell
   docker run --rm -e BASE_URL=http://host.docker.internal:8000 -v "${PWD}\loadtest:/scripts" grafana/k6 run /scripts/k6_smoke_and_load.js
   ```

3. **Trigger a chaos drill (simulate an SLO breach):**

   **Linux / macOS (bash):**
   ```bash
   curl -X POST http://localhost:8000/admin/chaos \
     -H "Content-Type: application/json" \
     -d '{"ready": true, "error_rate": 0.25, "extra_latency_ms": 400}'
   ```

   **Windows (PowerShell):**
   ```powershell
   Invoke-RestMethod -Method Post -Uri http://localhost:8000/admin/chaos -ContentType "application/json" -Body '{"ready": true, "error_rate": 0.25, "extra_latency_ms": 400}'
   ```

   Re-run the k6 load test from step 2 so sustained traffic (> 30s) drives `HighErrorRate` and `HighP95Latency` into **FIRING** in Prometheus/Grafana, then follow [`RUNBOOK.md`](RUNBOOK.md) to remediate.

   **Reset chaos back to healthy:**
   ```bash
   curl -X POST http://localhost:8000/admin/chaos \
     -H "Content-Type: application/json" \
     -d '{"ready": true, "error_rate": 0.0, "extra_latency_ms": 0}'
   ```
   ```powershell
   Invoke-RestMethod -Method Post -Uri http://localhost:8000/admin/chaos -ContentType "application/json" -Body '{"ready": true, "error_rate": 0.0, "extra_latency_ms": 0}'
   ```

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
