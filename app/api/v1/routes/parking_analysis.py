from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.schemas.parking_analysis import ParkingAnalysisResponse
from app.services.parking_analysis_service import ParkingAnalysisService

router = APIRouter()


def get_parking_analysis_service() -> ParkingAnalysisService:
    return ParkingAnalysisService()


@router.post(
    "/",
    response_model=ParkingAnalysisResponse,
    status_code=status.HTTP_501_NOT_IMPLEMENTED,
)
async def analyze_parking_image(
    image: Annotated[UploadFile, File(description="Parking lot image to analyze.")],
    service: Annotated[ParkingAnalysisService, Depends(get_parking_analysis_service)],
) -> ParkingAnalysisResponse:
    service.analyze_image(image)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Parking analysis is not implemented yet.",
    )
