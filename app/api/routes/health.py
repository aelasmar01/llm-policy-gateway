from fastapi import APIRouter, Request

from app.core.metrics import metrics_response

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(request: Request) -> dict[str, object]:
    checks = await request.app.state.readiness_checker()
    status = "ok" if all(checks.values()) else "degraded"
    return {"status": status, "checks": checks}


@router.get("/metrics")
async def metrics() -> object:
    return metrics_response()
