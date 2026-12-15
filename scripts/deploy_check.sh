#!/usr/bin/env bash
set -euo pipefail

# Pre/post-deployment validation & rollback script for pulse-sre-app
APP_URL="${APP_URL:-http://127.0.0.1:8000}"
PROM_URL="${PROM_URL:-http://127.0.0.1:9090}"
TARGET_TAG="${1:-latest}"
PREVIOUS_TAG="${2:-stable}"
MAX_RETRIES=12
SLEEP_SECONDS=3

log() {
  printf "[%s] %s\n" "$(date -u +"%Y-%m-%dT%H:%M:%SZ")" "$*"
}

check_endpoint() {
  local path="$1"
  curl -fsS --max-time 3 "${APP_URL}${path}" >/dev/null
}

rollback() {
  log "ERROR: Validation failed for tag '${TARGET_TAG}'. Rolling back to '${PREVIOUS_TAG}'..."
  APP_TAG="${PREVIOUS_TAG}" docker compose up -d app
  log "Rollback command executed for tag '${PREVIOUS_TAG}'."
  exit 1
}

log "Deploying pulse-sre-app with APP_TAG=${TARGET_TAG}..."
APP_TAG="${TARGET_TAG}" docker compose up -d app

log "Running post-deployment liveness and readiness checks..."
ready=0
for i in $(seq 1 "${MAX_RETRIES}"); do
  if check_endpoint "/healthz" && check_endpoint "/readyz"; then
    ready=1
    log "Health and readiness checks passed (attempt ${i}/${MAX_RETRIES})."
    break
  fi
  log "Waiting for service readiness (${i}/${MAX_RETRIES})..."
  sleep "${SLEEP_SECONDS}"
done

if [ "${ready}" -ne 1 ]; then
  rollback
fi

log "Verifying Prometheus metrics endpoint..."
if ! check_endpoint "/metrics"; then
  rollback
fi

log "Checking Prometheus target health..."
if curl -fsS --max-time 3 "${PROM_URL}/api/v1/targets" | grep -q '"health":"up"'; then
  log "Prometheus target pulse-sre-app is UP."
else
  log "WARN: Prometheus not reachable or target not yet UP; verify ${PROM_URL}/targets."
fi

log "Deployment validation succeeded for APP_TAG=${TARGET_TAG}."
