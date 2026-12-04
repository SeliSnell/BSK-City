"""Shared file-upload validation primitives.

These helpers validate uploaded image and PDF files (format, content sniffing
and size limit). Domain apps wrap them with their own type-specific rules so
the low-level checks stay in one place and both the properties and tenancies
modules share the same behaviour.
"""
import os
import warnings

from PIL import Image, UnidentifiedImageError
from rest_framework import serializers


MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

# Accepted image extensions mapped to their Pillow format name.
IMAGE_FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
}


def _check_size(uploaded_file):
    if uploaded_file.size > MAX_FILE_SIZE:
        raise serializers.ValidationError("Files must be 10 MB or smaller.")


def _extension(uploaded_file):
    return os.path.splitext(uploaded_file.name.replace("\\", "/"))[1].lower()


def validate_image_upload(uploaded_file):
    """Validate that ``uploaded_file`` is a real JPEG, PNG or WebP image."""
    extension = _extension(uploaded_file)
    expected_format = IMAGE_FORMATS.get(extension)
    if not expected_format:
        raise serializers.ValidationError("Images must be JPEG, PNG, or WebP files.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(uploaded_file)
            if image.format != expected_format:
                raise serializers.ValidationError(
                    "The image content does not match its file extension."
                )
            image.verify()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        UnidentifiedImageError,
    ) as exc:
        raise serializers.ValidationError("The uploaded image is not valid.") from exc
    finally:
        uploaded_file.seek(0)


def validate_pdf_upload(uploaded_file):
    """Validate that ``uploaded_file`` is a real PDF."""
    if _extension(uploaded_file) != ".pdf":
        raise serializers.ValidationError("Documents must be PDF files.")
    if uploaded_file.read(5) != b"%PDF-":
        raise serializers.ValidationError("The uploaded document is not a valid PDF.")
    uploaded_file.seek(0)


def validate_image_or_pdf(uploaded_file):
    """Validate an image or PDF selected by its file extension (10 MB max)."""
    _check_size(uploaded_file)
    extension = _extension(uploaded_file)
    if extension in IMAGE_FORMATS:
        validate_image_upload(uploaded_file)
    elif extension == ".pdf":
        validate_pdf_upload(uploaded_file)
    else:
        raise serializers.ValidationError(
            "Files must be a PDF, JPEG, PNG, or WebP."
        )
