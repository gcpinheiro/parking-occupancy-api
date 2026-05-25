from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.schemas.health import HealthResponse
from app.schemas.parking import ParkingAnalysisResponse
from app.services.parking_processor import ParkingProcessor, ReferenceImageNotFoundError

router = APIRouter(prefix="/parking", tags=["parking"])


def get_parking_processor() -> ParkingProcessor:
    return ParkingProcessor()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/analyze", response_model=ParkingAnalysisResponse)
async def analyze_parking_image(
    current_image: Annotated[
        UploadFile,
        File(alias="currentImage", description="Current parking space image to analyze."),
    ],
    processor: Annotated[ParkingProcessor, Depends(get_parking_processor)],
    debug: bool = False,
) -> ParkingAnalysisResponse:
    try:
        return await processor.analyze_uploaded_image(current_image=current_image, debug=debug)
    except ReferenceImageNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
