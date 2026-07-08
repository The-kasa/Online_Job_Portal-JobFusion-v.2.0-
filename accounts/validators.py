import magic
from django.conf import settings
from django.core.exceptions import ValidationError

ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def _get_file_mime_type(file):
    """
    Return the actual MIME type of an uploaded file by content sniffing
    (SEC-06), not by trusting the file extension or the client-supplied
    content_type header — either can be spoofed by renaming a file.

    Reads the first 2048 bytes and passes them to libmagic (via
    python-magic). File position is restored afterward so callers can
    keep processing the file normally.
    """
    initial_position = file.tell()
    file.seek(0)
    chunk = file.read(2048)
    file.seek(initial_position)
    return magic.from_buffer(chunk, mime=True)


def validate_image_size(file):
    max_mb = settings.MAX_IMAGE_UPLOAD_SIZE_MB
    if file.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Image file too large. Maximum size is {max_mb}MB.")

    mime_type = _get_file_mime_type(file)
    if mime_type not in ALLOWED_IMAGE_MIMES:
        raise ValidationError(
            "Uploaded file does not appear to be a valid image. "
            "Only JPEG, PNG, GIF, and WebP formats are supported."
        )


def validate_resume_file(file):
    max_mb = settings.MAX_RESUME_UPLOAD_SIZE_MB
    if file.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Resume file too large. Maximum size is {max_mb}MB.")
    if not file.name.lower().endswith(".pdf"):
        raise ValidationError("Resume must be a PDF file.")

    mime_type = _get_file_mime_type(file)
    if mime_type != "application/pdf":
        raise ValidationError(
            "Resume file content does not appear to be a valid PDF. "
            "Please upload a genuine PDF file."
        )
