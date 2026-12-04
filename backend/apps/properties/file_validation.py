from rest_framework import serializers
from common.file_validation import MAX_FILE_SIZE, validate_image_upload, validate_pdf_upload
from .models import PropertyFileType


def validate_property_file(uploaded_file, file_type):
    """Validate a property photo or document upload (10 MB max)."""
    if uploaded_file.size > MAX_FILE_SIZE:
        raise serializers.ValidationError("Files must be 10 MB or smaller.")

    if file_type == PropertyFileType.PHOTO:
        validate_image_upload(uploaded_file)
    elif file_type == PropertyFileType.DOCUMENT:
        validate_pdf_upload(uploaded_file)
    else:
        raise serializers.ValidationError("Select a valid property file type.")

    uploaded_file.seek(0)
