from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnalyzedParkingSpace(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    status: Literal["free", "occupied"]
    score: float = Field(ge=0.0, le=1.0)


class DebugImages(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    reference_gray: str = Field(alias="referenceGray")
    current_gray: str = Field(alias="currentGray")
    difference: str
    threshold: str
    roi_mask: str = Field(alias="roiMask")
    final_result: str = Field(alias="finalResult")


class ParkingAnalysisResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    total_spaces: int = Field(alias="totalSpaces", ge=0)
    free_spaces: int = Field(alias="freeSpaces", ge=0)
    occupied_spaces: int = Field(alias="occupiedSpaces", ge=0)
    spaces: list[AnalyzedParkingSpace]
    processed_image_base64: str = Field(alias="processedImageBase64")
    debug_images: DebugImages | None = Field(default=None, alias="debugImages")
