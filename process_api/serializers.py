from rest_framework import serializers


class ProcessOptionsSerializer(serializers.Serializer):
    apply_corrections = serializers.BooleanField(default=True)
    apply_enhancements = serializers.BooleanField(default=True)
    max_correction_attempts = serializers.IntegerField(default=1, min_value=0, max_value=3)
    return_format = serializers.ChoiceField(choices=["png", "jpeg", "jpg"], default="png")
    jpeg_quality = serializers.IntegerField(default=95, min_value=1, max_value=100)
    include_original = serializers.BooleanField(default=False)
    pdf_dpi = serializers.IntegerField(default=300, min_value=72, max_value=600)


class ProcessRequestSerializer(serializers.Serializer):
    document_type = serializers.ChoiceField(
        choices=[
            "document",
            "id_proofs",
            "shopfront",
            "inventory",
            "building_view",
            "rm_selfie",
        ],
        required=False,
        default="document",
        help_text="Optional document type to apply document-specific user-friendly messages.",
    )

    input_data = serializers.CharField(required=True, help_text="Base64 encoded input document")

    input_format = serializers.ChoiceField(
        choices=["png", "jpg", "jpeg", "tif", "tiff", "pdf"],
        required=True,
        help_text="Input format of the uploaded document",
    )

    options = ProcessOptionsSerializer(required=False)


class DefectSerializer(serializers.Serializer):
    defect_type = serializers.ChoiceField(
        choices=[
            "blur",
            "contrast",
            "skew",
            "orientation",
            "noise",
            "occlusion",
            "illegible_text",
            "poor_signage_visibility",
            "mirrored_content",
        ]
    )
    user_message = serializers.CharField(help_text="Human-readable message for end users")
    # suggested_action = serializers.CharField(help_text="Suggested action to fix the defect")
    severity = serializers.FloatField(min_value=0, max_value=1)
    confidence = serializers.FloatField(min_value=0, max_value=1)
    feature_contributions = serializers.DictField(
        child=serializers.FloatField(),
        required=False,
        help_text="Feature-level contributions (e.g., SHAP values)",
    )

    def get_user_message(self, obj):
        return None


class AssessmentResultSerializer(serializers.Serializer):
    classification = serializers.ChoiceField(choices=["fit", "unfit"])
    confidence = serializers.FloatField(min_value=0, max_value=1)
    defects = DefectSerializer(many=True)



class ProcessingMetricsSerializer(serializers.Serializer):
    assessment_time_ms = serializers.FloatField(required=False)
    correction_time_ms = serializers.FloatField(required=False)
    reassessment_time_ms = serializers.FloatField(required=False)
    enhancement_time_ms = serializers.FloatField(required=False)
    total_time_ms = serializers.FloatField(required=False)


class ImageResultSerializer(serializers.Serializer):
    image_index = serializers.IntegerField()
    original_assessment = AssessmentResultSerializer()
    correction_applied = serializers.BooleanField()
    corrections_performed = serializers.ListField(child=serializers.CharField(), required=False)
    final_assessment = AssessmentResultSerializer(allow_null=True)
    enhancement_applied = serializers.BooleanField()
    enhancements_performed = serializers.ListField(child=serializers.CharField(), required=False)
    processed_image = serializers.CharField(allow_null=True)
    original_image = serializers.CharField(allow_null=True, required=False)
    processing_metrics = ProcessingMetricsSerializer()



class ProcessingSummarySerializer(serializers.Serializer):
    total_images = serializers.IntegerField()
    fit_images = serializers.IntegerField()
    unfit_images = serializers.IntegerField()
    corrected_images = serializers.IntegerField(required=False)
    enhanced_images = serializers.IntegerField(required=False)
    uncorrectable_images = serializers.IntegerField(required=False)



class ErrorDetailsSerializer(serializers.Serializer):
    code = serializers.ChoiceField(
        choices=[
            "INVALID_INPUT",
            "UNSUPPORTED_FORMAT",
            "PROCESSING_FAILED",
            "INTERNAL_ERROR",
            "INVALID_OPTIONS",
        ]
    )
    message = serializers.CharField()
    details = serializers.CharField(required=False)
    field = serializers.CharField(required=False)


class ErrorResponseSerializer(serializers.Serializer):
    request_id = serializers.CharField()
    status = serializers.ChoiceField(choices=["error"])
    error = ErrorDetailsSerializer()


class ProcessResponseSerializer(serializers.Serializer):
    request_id = serializers.CharField()
    status = serializers.ChoiceField(choices=["success", "partial_success", "error"])
    processing_summary = ProcessingSummarySerializer()
    results = ImageResultSerializer(many=True)


class HealthResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["healthy", "degraded", "unhealthy"])
    timestamp = serializers.DateTimeField()
    version = serializers.CharField()
    dependencies = serializers.DictField(child=serializers.CharField())
