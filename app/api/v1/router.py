from fastapi import APIRouter

from app.api.v1.routes import health, parking_analysis

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(parking_analysis.router, prefix="/parking-analysis", tags=["parking-analysis"])
