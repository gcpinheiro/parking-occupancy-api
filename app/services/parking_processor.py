import base64
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from fastapi import UploadFile

from app.core.config import settings
from app.schemas.parking import AnalyzedParkingSpace, DebugImages, ParkingAnalysisResponse


FREE_COLOR = (0, 255, 0)
OCCUPIED_COLOR = (0, 0, 255)


class ReferenceImageNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class ParkingRoi:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class ReferenceComparisonStages:
    reference_gray: np.ndarray
    current_gray: np.ndarray
    difference: np.ndarray
    threshold: np.ndarray
    roi_mask: np.ndarray
    final_result: np.ndarray


class ParkingProcessor:
    def __init__(
        self,
        change_threshold: float = settings.reference_change_threshold,
        difference_threshold: int = settings.reference_difference_threshold,
        reference_image_path: str = settings.reference_image_path,
        fallback_reference_image_path: str = settings.fallback_reference_image_path,
    ) -> None:
        self.change_threshold = change_threshold
        self.difference_threshold = difference_threshold
        self.reference_image_path = Path(reference_image_path)
        self.fallback_reference_image_path = Path(fallback_reference_image_path)

    async def analyze_uploaded_image(
        self,
        current_image: UploadFile,
        debug: bool = False,
    ) -> ParkingAnalysisResponse:
        self._validate_image_file(current_image, "currentImage")

        reference = self._load_reference_image()
        current = self._decode_image(await current_image.read(), "currentImage")

        analyzed_space, processed_image, stages = self._analyze_reference_comparison(reference, current)
        occupied_spaces = 1 if analyzed_space.status == "occupied" else 0

        return ParkingAnalysisResponse(
            totalSpaces=1,
            freeSpaces=1 - occupied_spaces,
            occupiedSpaces=occupied_spaces,
            spaces=[analyzed_space],
            processedImageBase64=self._encode_image_to_base64(processed_image),
            debugImages=self._build_debug_images(stages) if debug else None,
        )

    def _validate_image_file(self, image: UploadFile, field_name: str) -> None:
        if image.content_type is None or not image.content_type.startswith("image/"):
            raise ValueError(f"{field_name} must be an image.")

    def _load_reference_image(self) -> np.ndarray:
        # Fixed-camera mode uses one empty-space reference stored by the
        # backend. The client sends only the current frame; all comparisons are
        # made against this controlled background image.
        reference_path = self._resolve_reference_image_path()
        reference_image = cv2.imread(str(reference_path), cv2.IMREAD_COLOR)
        if reference_image is None:
            raise ValueError("Reference image could not be decoded as an image.")
        return reference_image

    def _resolve_reference_image_path(self) -> Path:
        if self.reference_image_path.exists():
            return self.reference_image_path
        if self.fallback_reference_image_path.exists():
            return self.fallback_reference_image_path
        raise ReferenceImageNotFoundError("Reference image not found.")

    def _decode_image(self, image_bytes: bytes, field_name: str) -> np.ndarray:
        if not image_bytes:
            raise ValueError(f"{field_name} is empty.")

        image_array = np.frombuffer(image_bytes, dtype=np.uint8)
        decoded_image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        if decoded_image is None:
            raise ValueError(f"{field_name} could not be decoded as an image.")
        return decoded_image

    def _analyze_reference_comparison(
        self,
        reference: np.ndarray,
        current: np.ndarray,
    ) -> tuple[AnalyzedParkingSpace, np.ndarray, ReferenceComparisonStages]:
        # Fixed-camera assumption: both images are expected to show the same
        # monitored parking spot from the same viewpoint. The empty reference
        # image represents the background/asphalt state, and the current image
        # is compared against it to find new objects inside the space.
        current = self._resize_to_reference(reference, current)
        roi = self._build_central_parking_roi(reference.shape)

        # Grayscale removes color dependency so the comparison focuses on
        # intensity changes caused by an object/car entering the monitored spot.
        reference_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
        current_gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY)

        # Gaussian blur reduces camera noise and small texture differences.
        reference_blur = cv2.GaussianBlur(reference_gray, (5, 5), 0)
        current_blur = cv2.GaussianBlur(current_gray, (5, 5), 0)

        # Absolute difference highlights pixels that changed between the empty
        # reference and current frame. A car should create a large connected
        # changed region inside the ROI.
        difference = cv2.absdiff(reference_blur, current_blur)

        # Thresholding turns the difference image into a binary mask of changed
        # pixels. Morphology removes isolated noise and connects object regions.
        _, threshold_image = cv2.threshold(difference, self.difference_threshold, 255, cv2.THRESH_BINARY)
        threshold_image = self._clean_change_mask(threshold_image)

        roi_mask = self._create_roi_mask(reference.shape, roi)
        changed_pixel_ratio = self._calculate_changed_pixel_ratio(threshold_image, roi_mask)
        status = "occupied" if changed_pixel_ratio > self.change_threshold else "free"

        processed_image = current.copy()
        self._draw_result(processed_image, roi, status, changed_pixel_ratio)

        stages = ReferenceComparisonStages(
            reference_gray=reference_gray,
            current_gray=current_gray,
            difference=difference,
            threshold=threshold_image,
            roi_mask=roi_mask,
            final_result=processed_image.copy(),
        )
        analyzed_space = AnalyzedParkingSpace(id=1, status=status, score=round(changed_pixel_ratio, 4))
        return analyzed_space, processed_image, stages

    def _resize_to_reference(self, reference: np.ndarray, current: np.ndarray) -> np.ndarray:
        reference_height, reference_width = reference.shape[:2]
        current_height, current_width = current.shape[:2]
        if (current_width, current_height) == (reference_width, reference_height):
            return current

        return cv2.resize(current, (reference_width, reference_height), interpolation=cv2.INTER_AREA)

    def _build_central_parking_roi(self, image_shape: tuple[int, ...]) -> ParkingRoi:
        image_height, image_width = image_shape[:2]
        return ParkingRoi(
            x=int(image_width * 0.20),
            y=int(image_height * 0.25),
            width=int(image_width * 0.60),
            height=int(image_height * 0.65),
        )

    def _clean_change_mask(self, threshold_image: np.ndarray) -> np.ndarray:
        opening_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        dilation_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
        cleaned = cv2.morphologyEx(threshold_image, cv2.MORPH_OPEN, opening_kernel)
        return cv2.dilate(cleaned, dilation_kernel, iterations=2)

    def _create_roi_mask(self, image_shape: tuple[int, ...], roi: ParkingRoi) -> np.ndarray:
        image_height, image_width = image_shape[:2]
        mask = np.zeros((image_height, image_width), dtype=np.uint8)
        cv2.rectangle(mask, (roi.x, roi.y), (roi.x + roi.width, roi.y + roi.height), 255, -1)
        return mask

    def _calculate_changed_pixel_ratio(self, threshold_image: np.ndarray, roi_mask: np.ndarray) -> float:
        roi_changes = cv2.bitwise_and(threshold_image, threshold_image, mask=roi_mask)
        changed_pixels = cv2.countNonZero(roi_changes)
        total_roi_pixels = cv2.countNonZero(roi_mask)
        if total_roi_pixels == 0:
            return 0.0

        # The score is the proportion of the monitored parking-space ROI that
        # changed compared with the empty reference. Higher scores mean stronger
        # evidence that a large object/car is present.
        return changed_pixels / total_roi_pixels

    def _draw_result(self, image: np.ndarray, roi: ParkingRoi, status: str, score: float) -> None:
        color = OCCUPIED_COLOR if status == "occupied" else FREE_COLOR
        label = "OCCUPIED" if status == "occupied" else "FREE"
        top_left = (roi.x, roi.y)
        bottom_right = (roi.x + roi.width, roi.y + roi.height)

        cv2.rectangle(image, top_left, bottom_right, color, 4)
        cv2.putText(
            image,
            f"{label} - {score * 100:.2f}%",
            (roi.x, max(roi.y - 12, 24)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            color,
            2,
            cv2.LINE_AA,
        )

    def _build_debug_images(self, stages: ReferenceComparisonStages) -> DebugImages:
        return DebugImages(
            referenceGray=self._encode_image_to_base64(self._to_bgr(stages.reference_gray)),
            currentGray=self._encode_image_to_base64(self._to_bgr(stages.current_gray)),
            difference=self._encode_image_to_base64(self._to_bgr(stages.difference)),
            threshold=self._encode_image_to_base64(self._to_bgr(stages.threshold)),
            roiMask=self._encode_image_to_base64(self._to_bgr(stages.roi_mask)),
            finalResult=self._encode_image_to_base64(stages.final_result),
        )

    def _to_bgr(self, image: np.ndarray) -> np.ndarray:
        if len(image.shape) == 2:
            return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        return image

    def _encode_image_to_base64(self, image: np.ndarray) -> str:
        success, image_buffer = cv2.imencode(".jpg", image)
        if not success:
            raise ValueError("Image could not be encoded.")

        encoded_image = base64.b64encode(image_buffer).decode("utf-8")
        return f"data:image/jpeg;base64,{encoded_image}"
