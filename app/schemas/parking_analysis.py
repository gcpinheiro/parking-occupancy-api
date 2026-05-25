from pydantic import BaseModel, Field


class ParkingSpace(BaseModel):
    id: int
    x: int
    y: int
    width: int
    height: int
    is_occupied: bool


class ParkingStatistics(BaseModel):
    total_spaces: int = Field(ge=0)
    occupied_spaces: int = Field(ge=0)
    free_spaces: int = Field(ge=0)


class ParkingAnalysisResponse(BaseModel):
    statistics: ParkingStatistics
    spaces: list[ParkingSpace]
    annotated_image: str | None = None
