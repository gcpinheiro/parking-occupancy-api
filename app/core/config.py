from pydantic import BaseModel


class Settings(BaseModel):
    project_name: str = "Parking Occupancy API"
    version: str = "0.1.0"
    reference_image_path: str = "assets/reference-space.jpg"
    fallback_reference_image_path: str = "assets/reference-space.png"
    reference_change_threshold: float = 0.08
    reference_difference_threshold: int = 20
    cors_allowed_origins: list[str] = ["http://localhost:4200", "http://127.0.0.1:4200"]


settings = Settings()
