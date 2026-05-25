import os

from pydantic import BaseModel


def _parse_cors_origins() -> list[str]:
    raw_origins = os.getenv("CORS_ALLOWED_ORIGINS")
    if not raw_origins:
        return ["http://localhost:4200", "http://127.0.0.1:4200"]

    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


class Settings(BaseModel):
    project_name: str = "Parking Occupancy API"
    version: str = "0.1.0"
    reference_image_path: str = "assets/reference-space.jpg"
    fallback_reference_image_path: str = "assets/reference-space.png"
    reference_change_threshold: float = 0.08
    reference_difference_threshold: int = 20
    cors_allowed_origins: list[str] = _parse_cors_origins()
    cors_allowed_origin_regex: str = r"https://.*\.vercel\.app"


settings = Settings()
