from fastapi import APIRouter

from app.api.v1.endpoints import alerts, health, ranges


api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(ranges.router, tags=["ranges"])
api_router.include_router(alerts.router, tags=["alerts"])
