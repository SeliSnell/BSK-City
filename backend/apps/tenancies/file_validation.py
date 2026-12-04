from common.file_validation import validate_image_or_pdf


def validate_tenancy_document(uploaded_file):
    """Validate an uploaded tenancy document (PDF, JPEG, PNG or WebP).

    Tenancy documents cover signed agreements, identity documents, inspection
    reports and handover records, so both PDFs and scanned images are accepted.
    """
    validate_image_or_pdf(uploaded_file)
