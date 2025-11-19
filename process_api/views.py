import base64
from datetime import datetime
import logging
import time
import traceback
import uuid

from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.utils import extend_schema
from idrs_docprep.assessment.assessment_service import AssessmentService
from idrs_docprep.core.document import DocumentLoader
from idrs_docprep.correction.service import CorrectionService
from idrs_docprep.enhancement.service import EnhancementService
from rest_framework import status as http_status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .config import ASSESSMENT_MODEL_PATH, FEATURE_CONFIG_PATH
from .serializers import (
    ErrorResponseSerializer,
    HealthResponseSerializer,
    ProcessRequestSerializer,
    ProcessResponseSerializer,
)
from .utils import encode_to_base64, generate_request_id

logger = logging.getLogger(__name__)

# Supported formats map
_SUPPORTED_FORMATS = {"png", "jpg", "jpeg", "tif", "tiff", "pdf"}
_MIME_MAP = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "tif": "image/tiff",
    "tiff": "image/tiff",
    "pdf": "application/pdf",
}

DEFAULT_JPEG_QUALITY = 95
DEFAULT_PDF_DPI = 300


def _is_base64(s: str) -> bool:
    """Quick base64 validity check."""
    try:
        # Accept str input; decode ignoring newlines
        if not isinstance(s, str) or len(s.strip()) == 0:
            return False
        # Padding fix: base64.b64decode will raise if invalid
        base64.b64decode(s, validate=True)
        return True
    except Exception:
        return False


def _serialize_defects(defects):
    """Convert a list of ImageDefect objects (or single object) into serializable dicts."""
    if defects is None:
        return None
    if isinstance(defects, list):
        return [d.to_dict() if hasattr(d, "to_dict") else d for d in defects]
    elif hasattr(defects, "to_dict"):
        return defects.to_dict()
    return defects


def _build_defect_object(defect_obj_or_dict, document_type: str):
    """
    Build defect dict with user_message=None and NO suggested_action field.
    """
    if defect_obj_or_dict is None:
        return None

    # Normalize to dict
    if hasattr(defect_obj_or_dict, "to_dict"):
        base = defect_obj_or_dict.to_dict()
    elif hasattr(defect_obj_or_dict, "__dict__") and not isinstance(defect_obj_or_dict, dict):
        base = dict(defect_obj_or_dict.__dict__)
    elif isinstance(defect_obj_or_dict, dict):
        base = dict(defect_obj_or_dict)
    else:
        base = {"defect_type": str(defect_obj_or_dict)}

    defect_type = (
        base.get("defect_type")
        or base.get("type")
        or base.get("name")
        or ""
    )

    severity = base.get("severity", 0.0)
    confidence = base.get("confidence", base.get("probability", 0.0))
    feature_contributions = base.get("feature_contributions", None)

    defect_out = {
        "defect_type": defect_type,
        "user_message": None,     # <-- always null
        "severity": severity,
        "confidence": confidence,
        "document_type_specific": False,
    }

    if feature_contributions is not None:
        defect_out["feature_contributions"] = feature_contributions

    return defect_out


@api_view(["GET"])
def health_check(request):
    data = {
        "status": "healthy",
        "timestamp": datetime.utcnow(),
        "version": "1.0.0",
        "dependencies": {
            "database": "connected",
            "model": "loaded",
            "storage": "available",
        },
    }
    serializer = HealthResponseSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    return Response(serializer.data)


@extend_schema(
    request=ProcessRequestSerializer,
    responses={
        200: ProcessResponseSerializer,
        400: ErrorResponseSerializer,
        422: ErrorResponseSerializer,
        500: ErrorResponseSerializer,
    },
    summary="Process document for quality assessment and correction",
    description="Assess document quality, correct unfit images, and enhance fit images.",
)
@csrf_exempt
@api_view(["POST"])
def process_document(request):
    """
    POST /process
    Accepts JSON:
      - input_data: base64 string
      - input_format: png/jpeg/jpg/tiff/tif/pdf
      - document_type: optional enum (id_proofs, shopfront, inventory, building_view, rm_selfie)
    """

    request_start_time = time.perf_counter()

    request_id = (
        generate_request_id()
        if "generate_request_id" in globals()
        else f"req_{uuid.uuid4().hex[:12]}"
    )

    serializer = ProcessRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            ErrorResponseSerializer(
                data={
                    "request_id": request_id,
                    "status": "error",
                    "error": {
                        "code": "INVALID_INPUT",
                        "message": str(serializer.errors),
                    },
                }
            ).initial_data,
            status=http_status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    input_data = data.get("input_data")
    input_format = data.get("input_format", "").lower()
    options = data.get("options", {}) or {}
    include_original = options.get("include_original", False)

    # Extract document_type (default handled by serializer but be defensive)
    document_type = data.get("document_type") or "id_proofs"

    # Validate base64 and format
    if not _is_base64(input_data):
        return Response(
            {
                "request_id": request_id,
                "status": "error",
                "error": {"code": 400, "message": "Invalid base64 in 'input_data'."},
            },
            status=http_status.HTTP_400_BAD_REQUEST,
        )

    if input_format not in _SUPPORTED_FORMATS:
        return Response(
            {
                "request_id": request_id,
                "status": "error",
                "error": {
                    "code": 400,
                    "message": f"Unsupported 'input_format' '{input_format}'. Supported: {sorted(list(_SUPPORTED_FORMATS))}",
                },
            },
            status=http_status.HTTP_400_BAD_REQUEST,
        )

    mime_type = _MIME_MAP.get(input_format)

    logger.info(
        f"[{request_id}] Request received for format={input_format}, document_type={document_type}"
    )

    # Step 1: Load document
    try:
        doc = DocumentLoader.from_base64(input_data, f"input.{input_format}", mime_type)
        doc.load()
    except Exception as e:
        tb = traceback.format_exc()
        return Response(
            {
                "request_id": request_id,
                "status": "error",
                "error": {
                    "code": 422,
                    "message": f"Document load failed: {str(e)}",
                    "details": tb,
                },
            },
            status=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    logger.info(f"[{request_id}] Document loaded successfully with {len(doc.images)} images.")

    # Step 2: Initial assessment (assess all images once)
    try:
        assessment_service = AssessmentService(
            assessment_model_path=ASSESSMENT_MODEL_PATH,
            feature_config_path=FEATURE_CONFIG_PATH,
        )

        assessment_start = time.perf_counter()
        initial_assessment = assessment_service.assess(doc)
        assessment_end = time.perf_counter()

        initial_assessment_time_ms = (assessment_end - assessment_start) * 1000
    except Exception as e:
        tb = traceback.format_exc()
        return Response(
            {
                "request_id": request_id,
                "status": "error",
                "error": {
                    "code": 500,
                    "message": f"Assessment failed: {str(e)}",
                    "details": tb,
                },
            },
            status=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    logger.info(
        f"[{request_id}] Initial assessment complete in {initial_assessment_time_ms:.2f}ms."
    )

    # Step 3: Per-image processing
    results = []
    processing_errors = 0
    uncorrectable_images = 0
    corrected_images = 0
    enhanced_images = 0
    fit_images_initial = 0
    total_images = len(doc.images or [])

    # Create service instances once (for performance)
    enhancement_service = EnhancementService()
    correction_service = CorrectionService()

    for i in range(total_images):
        image = doc.images[i]
        classification = initial_assessment.predicted_classes[i]
        confidence = initial_assessment.predicted_probabilities[i]
        defects = initial_assessment.defects[i]

        if classification == "fit":
            fit_images_initial += 1

        # Build user-friendly defects for original assessment
        try:
            original_defects_built = []
            if defects:
                for d in defects:
                    built = _build_defect_object(d, document_type=document_type)
                    if built:
                        original_defects_built.append(built)
        except Exception:
            # fallback: try serializing raw defects
            original_defects_built = _serialize_defects(defects) or []

        result = {
            "image_index": i,
            "original_assessment": {
                "classification": classification,
                "confidence": confidence,
                "defects": original_defects_built,
            },
            # defaults
            "correction_applied": False,
            "corrections_performed": [],
            "final_assessment": None,
            "enhancement_applied": False,
            "enhancements_performed": [],
            "processed_image": None,
            "processing_metrics": {},
        }

        if include_original:
            try:
                result["original_image"] = encode_to_base64(image)
            except Exception:
                result["original_image"] = None

        start_ts = time.perf_counter()
        try:
            if classification == "fit":
                # FIT PATH: Enhance → Add directly (NO re-assessment)
                logger.debug(f"[{request_id}] Image {i}: FIT path - starting enhancement")

                enh_start = time.perf_counter()
                enhanced_image, enhancement_result = enhancement_service.enhance(image)
                enh_end = time.perf_counter()

                result["enhancement_applied"] = True
                result["enhancements_performed"] = getattr(
                    enhancement_result, "applied_enhancements", []
                )
                result["processing_metrics"]["enhancement_time_ms"] = (enh_end - enh_start) * 1000

                # Add directly without re-assessment
                doc.add_processed_image(enhanced_image, i)

                try:
                    result["processed_image"] = encode_to_base64(enhanced_image)
                except Exception:
                    result["processed_image"] = None

                enhanced_images += 1
                logger.info(f"[{request_id}] Image {i}: Enhanced successfully")

            else:
                # UNFIT PATH: Correct → Re-assess → Add if FIT (NO enhancement)
                logger.debug(f"[{request_id}] Image {i}: UNFIT path - starting correction")

                corr_start = time.perf_counter()
                corrected_image, correction_result = correction_service.correct(image, defects)
                corr_end = time.perf_counter()

                result["correction_applied"] = True
                result["corrections_performed"] = getattr(
                    correction_result, "applied_corrections", []
                )
                result["processing_metrics"]["correction_time_ms"] = (corr_end - corr_start) * 1000

                # Re-assess the corrected image
                reassess_start = time.perf_counter()
                post_correction_assessment = assessment_service.assess_image(corrected_image)
                reassess_end = time.perf_counter()

                result["processing_metrics"]["reassessment_time_ms"] = (
                    reassess_end - reassess_start
                ) * 1000

                # Build final_assessment defects with user messages
                final_defects_built = []
                try:
                    if post_correction_assessment.defects:
                        for d in post_correction_assessment.defects:
                            built = _build_defect_object(d, document_type=document_type)
                            if built:
                                final_defects_built.append(built)
                except Exception:
                    final_defects_built = (
                        _serialize_defects(post_correction_assessment.defects) or []
                    )

                result["final_assessment"] = {
                    "classification": post_correction_assessment.classification,
                    "confidence": post_correction_assessment.confidence,
                    "defects": final_defects_built,
                }

                logger.debug(
                    f"[{request_id}] Image {i}: Post-correction assessment = {post_correction_assessment.classification}"
                )

                # Check if correction made it FIT
                if post_correction_assessment.classification == "fit":
                    # SUCCESS: Add corrected image directly (NO enhancement after correction)
                    doc.add_processed_image(corrected_image, i)

                    try:
                        result["processed_image"] = encode_to_base64(corrected_image)
                    except Exception:
                        result["processed_image"] = None

                    corrected_images += 1
                    logger.info(f"[{request_id}] Image {i}: Corrected successfully and now FIT")
                else:
                    # FAILED: Correction did not make it FIT
                    result["processed_image"] = None
                    uncorrectable_images += 1
                    logger.warning(f"[{request_id}] Image {i}: Remains UNFIT after correction")

        except Exception as e:
            # capture per-image error but continue processing remaining images
            tb = traceback.format_exc()
            result["error"] = f"Processing failed: {str(e)}"
            result["processing_metrics"]["error_trace"] = tb
            processing_errors += 1
            logger.error(f"[{request_id}] Error processing image {i}: {str(e)}\n{tb}")

        end_ts = time.perf_counter()
        result["processing_metrics"]["total_image_time_ms"] = (end_ts - start_ts) * 1000

        # append result preserving order
        results.append(result)

        logger.info(
            f"[{request_id}] Processing image {i + 1}/{total_images} - original_class={classification}"
        )
    request_end_time = time.perf_counter()

    # Step 4: Build summary and status
    summary = {
        "total_images": total_images,
        "fit_images": fit_images_initial,
        "unfit_images": total_images - fit_images_initial,
        "corrected_images": corrected_images,
        "enhanced_images": enhanced_images,
        "uncorrectable_images": uncorrectable_images,
        "processing_errors": processing_errors,
        "total_processing_time_ms": (request_end_time - request_start_time) * 1000,
        "initial_assessment_time_ms": initial_assessment_time_ms,
    }

    # Determine top-level status
    if processing_errors > 0:
        # if some images succeeded, mark partial_success, else error
        successful_ops = enhanced_images + corrected_images
        status_str = "partial_success" if successful_ops > 0 else "error"
    elif uncorrectable_images > 0:
        # no processing errors but some images remain uncorrectable
        status_str = "partial_success"
    else:
        status_str = "success"

    response_body = {
        "request_id": request_id,
        "status": status_str,
        "processing_summary": summary,
        "results": results,
    }

    logger.info(
        f"[{request_id}] Completed processing all images. Status: {status_str}, Summary: {summary}"
    )

    if status_str == "success":
        http_code = http_status.HTTP_200_OK
    elif status_str == "partial_success":
        http_code = http_status.HTTP_200_OK
    else:
        http_code = http_status.HTTP_500_INTERNAL_SERVER_ERROR

    return Response(response_body, status=http_code)
