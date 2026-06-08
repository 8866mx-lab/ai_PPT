"""Health check routes."""

from fastapi import APIRouter

from pycore.api.responses import APIResponse, success_response

router = APIRouter(tags=["health"])


@router.get("/health", response_model=APIResponse[dict[str, str]])
async def health_check() -> APIResponse[dict[str, str]]:
    """Return service health for infrastructure verification."""
    return success_response({"status": "ok", "version": "0.1.0"})
