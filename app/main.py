import asyncio
import random
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

# Prometheus metrics (4 Golden Signals: Latency, Traffic, Errors, Saturation/Readiness)
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests processed",
    ["method", "path", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.3, 0.5, 1.0, 2.5),
)
TRANSACTIONS_TOTAL = Counter(
    "transactions_total",
    "Total payment transactions by outcome",
    ["outcome"],
)
APP_READY_STATE = Gauge(
    "app_ready_state",
    "Readiness state of the service (1=ready, 0=degraded)",
)


class ChaosConfig(BaseModel):
    ready: bool = True
    error_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    extra_latency_ms: int = Field(default=0, ge=0, le=5000)


class TransactionRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=64)
    amount: float = Field(..., gt=0)
    currency: str = Field(default="IDR", min_length=3, max_length=3)


class ServiceState:
    def __init__(self) -> None:
        self.chaos = ChaosConfig()
        self.transactions: Dict[str, dict] = {}


state = ServiceState()


@asynccontextmanager
async def lifespan(_: FastAPI):
    APP_READY_STATE.set(1)
    yield
    APP_READY_STATE.set(0)


app = FastAPI(
    title="Pulse SRE — Payment Telemetry Service",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    # Skip self-instrumentation overhead on /metrics
    if request.url.path == "/metrics":
        return await call_next(request)

    start = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration = time.perf_counter() - start
        route = request.scope.get("route")
        path_label = route.path if route else request.url.path
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method,
            path=path_label,
            status=str(status_code),
        ).inc()
        HTTP_REQUEST_DURATION.labels(
            method=request.method,
            path=path_label,
        ).observe(duration)


@app.get("/healthz")
async def healthz() -> dict:
    """Liveness probe."""
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict:
    """Readiness probe; returns 503 when chaos marks service unready."""
    if not state.chaos.ready:
        APP_READY_STATE.set(0)
        raise HTTPException(status_code=503, detail="service degraded")
    APP_READY_STATE.set(1)
    return {"status": "ready"}


@app.get("/metrics")
async def metrics() -> Response:
    """Expose Prometheus metrics."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/api/v1/transactions", status_code=201)
async def create_transaction(payload: TransactionRequest) -> dict:
    """Simulate a payment transaction with optional chaos latency/errors."""
    if state.chaos.extra_latency_ms > 0:
        await asyncio.sleep(state.chaos.extra_latency_ms / 1000.0)

    if state.chaos.error_rate > 0 and random.random() < state.chaos.error_rate:
        TRANSACTIONS_TOTAL.labels(outcome="failed").inc()
        raise HTTPException(status_code=500, detail="upstream payment gateway timeout")

    tx_id = f"tx_{uuid.uuid4().hex[:12]}"
    record = {
        "id": tx_id,
        "user_id": payload.user_id,
        "amount": payload.amount,
        "currency": payload.currency.upper(),
        "status": "settled",
    }
    state.transactions[tx_id] = record
    TRANSACTIONS_TOTAL.labels(outcome="settled").inc()
    return record


@app.get("/api/v1/transactions/{tx_id}")
async def get_transaction(tx_id: str) -> dict:
    record = state.transactions.get(tx_id)
    if not record:
        raise HTTPException(status_code=404, detail="transaction not found")
    return record


@app.post("/admin/chaos")
async def configure_chaos(config: ChaosConfig) -> dict:
    """Toggle fault injection for incident-response and SLO breach drills."""
    state.chaos = config
    APP_READY_STATE.set(1 if config.ready else 0)
    return {"chaos": state.chaos.model_dump()}
