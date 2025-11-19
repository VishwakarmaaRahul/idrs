import base64
from typing import Tuple
import uuid

import cv2
from idrs_docprep.core.document import Image

# ============================================================
#   IMAGE UTILITIES
# ============================================================


def encode_to_base64(image: Image, format: str = "png") -> str:
    """Convert Image to base64 string."""
    success, buffer = cv2.imencode(f".{format}", image.data)
    if not success:
        raise ValueError("Image encoding failed")
    return base64.b64encode(buffer).decode("utf-8")


def generate_request_id() -> str:
    """Generate unique request ID."""
    return f"req_{uuid.uuid4().hex[:12]}"


# ============================================================
#   DEFECT MESSAGE UTILITIES
# ============================================================

# Base defect messages shared across document types
_BASE_MESSAGES = {
    "blur": (
        "The image is blurry.",
        "Hold your phone steady and retake the photo in good lighting.",
    ),
    "contrast": (
        "The image is too dark or too bright.",
        "Take the photo in better lighting conditions.",
    ),
    "skew": (
        "The document appears tilted or skewed.",
        "Place the document flat and take the photo from directly above.",
    ),
    "orientation": (
        "The image orientation is incorrect.",
        "Rotate your phone and retake the photo in the correct orientation.",
    ),
    "noise": (
        "The image has too much grain or noise.",
        "Take the photo in better lighting without using digital zoom.",
    ),
    "occlusion": (
        "Part of the document is covered or cut off.",
        "Ensure the entire document is visible and nothing is blocking it.",
    ),
}

# Shopfront-specific messages
_SHOPFRONT_MESSAGES = {
    "illegible_text": (
        "The shop name/board is not clearly readable.",
        "Move closer to the shop and ensure the board is clearly visible in the photo.",
    ),
    "poor_signage_visibility": (
        "The shop signage is not clearly visible.",
        "Take the photo from directly in front of the shop in daylight.",
    ),
    "mirrored_content": (
        "The image appears to be flipped or mirrored.",
        "Please retake the photo. The shop name should be readable from left to right.",
    ),
}

# Generic fallback message
_DEFAULT_MESSAGE = (
    "An issue was detected in the image.",
    "Retake the photo ensuring the whole document is visible and well-lit.",
)


def get_defect_messages(defect_type: str, document_type: str) -> Tuple[str, str]:
    """
    Return (user_message, suggested_action) for a given defect_type and document_type.
    Priorities:
    1. Document-specific message
    2. Base message
    3. Fallback message
    """
    if not defect_type:
        return _DEFAULT_MESSAGE

    defect_type = defect_type.lower()
    document_type = (document_type or "").lower()

    # Shopfront-specific overrides
    if document_type == "shopfront" and defect_type in _SHOPFRONT_MESSAGES:
        return _SHOPFRONT_MESSAGES[defect_type]

    # Base messages
    if defect_type in _BASE_MESSAGES:
        return _BASE_MESSAGES[defect_type]

    # Unknown defect
    return _DEFAULT_MESSAGE


def is_document_specific(defect_type: str, document_type: str) -> bool:
    """
    Return True if defect_type is specific to the provided document_type.
    """
    if not defect_type:
        return False

    defect_type = defect_type.lower()
    document_type = (document_type or "").lower()

    if document_type == "shopfront" and defect_type in _SHOPFRONT_MESSAGES:
        return True

    return False
