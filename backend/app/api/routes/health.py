from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health", summary="Application liveness")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", summary="Application readiness")
async def readiness_check() -> dict[str, str]:
    # Database connectivity is added with the persistence milestone.
    return {"status": "ready"}
