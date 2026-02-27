from dataclasses import dataclass

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.responses import Response

REQUEST_COUNT = Counter(
    "gateway_requests_total",
    "Total gateway requests",
    ["tenant", "provider", "model", "decision"],
)
LATENCY_SECONDS = Histogram(
    "gateway_request_latency_seconds",
    "Gateway request latency in seconds",
    ["tenant", "provider", "model", "decision"],
    buckets=(0.01, 0.025, 0.05, 0.08, 0.1, 0.15, 0.25, 0.5, 1.0, 2.0),
)
POLICY_DENY_COUNT = Counter(
    "gateway_policy_denies_total",
    "Policy deny count by reason",
    ["reason"],
)
COST_TOTAL_USD = Counter(
    "gateway_cost_total_usd",
    "Accumulated request cost in USD",
    ["tenant", "model"],
)
CACHE_EVENTS = Counter(
    "gateway_cache_events_total",
    "Cache events",
    ["tenant", "event"],
)


@dataclass(slots=True)
class RequestMetric:
    tenant: str
    provider: str
    model: str
    decision: str
    latency_seconds: float
    cost_usd: float


def record_request_metric(metric: RequestMetric) -> None:
    labels = {
        "tenant": metric.tenant,
        "provider": metric.provider,
        "model": metric.model,
        "decision": metric.decision,
    }
    REQUEST_COUNT.labels(**labels).inc()
    LATENCY_SECONDS.labels(**labels).observe(metric.latency_seconds)
    if metric.cost_usd > 0:
        COST_TOTAL_USD.labels(tenant=metric.tenant, model=metric.model).inc(metric.cost_usd)


def metrics_response() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
