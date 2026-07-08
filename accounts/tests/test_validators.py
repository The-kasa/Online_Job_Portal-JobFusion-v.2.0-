from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from accounts.validators import validate_image_size, validate_resume_file

VALID_PDF_BYTES = b"%PDF-1.4\n%test content"
VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
VALID_GIF_BYTES = b"GIF87a" + b"\x00" * 20
VALID_WEBP_BYTES = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 20
TIFF_BYTES = b"II*\x00" + b"\x00" * 20  # a real image format, but not in ALLOWED_IMAGE_MIMES
EXE_BYTES = b"MZ\x90\x00\x03\x00\x00\x00"  # Windows PE header — not a PDF or an image


class _FakeFile:
    """
    Minimal stand-in for an uploaded file — only .size/.name are read
    before either validator's size/extension check would raise, so a full
    SimpleUploadedFile isn't needed for those specific (raising) cases.
    Any case that reaches the MIME-sniffing step needs a real
    SimpleUploadedFile with real content instead (see below).
    """

    def __init__(self, size, name="file.pdf"):
        self.size = size
        self.name = name


class ValidateImageSizeTests(TestCase):
    def test_within_limit_and_valid_jpeg_passes(self):
        # settings.MAX_IMAGE_UPLOAD_SIZE_MB default is 2MB.
        file = SimpleUploadedFile("photo.jpg", VALID_JPEG_BYTES)
        validate_image_size(file)  # no exception

    def test_within_limit_and_valid_png_passes(self):
        file = SimpleUploadedFile("photo.png", VALID_PNG_BYTES)
        validate_image_size(file)  # no exception

    def test_within_limit_and_valid_gif_passes(self):
        file = SimpleUploadedFile("photo.gif", VALID_GIF_BYTES)
        validate_image_size(file)  # no exception

    def test_within_limit_and_valid_webp_passes(self):
        file = SimpleUploadedFile("photo.webp", VALID_WEBP_BYTES)
        validate_image_size(file)  # no exception

    def test_over_limit_raises_before_mime_check(self):
        file = _FakeFile(size=3 * 1024 * 1024)  # 3MB > 2MB default
        with self.assertRaises(ValidationError):
            validate_image_size(file)

    def test_non_image_content_raises(self):
        """SEC-06: a renamed non-image file (e.g. an executable) must be rejected
        by content, regardless of its extension or client-declared content_type."""
        file = SimpleUploadedFile("photo.jpg", EXE_BYTES, content_type="image/jpeg")
        with self.assertRaises(ValidationError):
            validate_image_size(file)

    def test_disallowed_image_format_raises(self):
        """TIFF is a real image format libmagic recognizes, but it isn't in
        ALLOWED_IMAGE_MIMES — only common web formats are accepted."""
        file = SimpleUploadedFile("photo.tiff", TIFF_BYTES)
        with self.assertRaises(ValidationError):
            validate_image_size(file)

    def test_empty_file_raises(self):
        file = SimpleUploadedFile("empty.jpg", b"")
        with self.assertRaises(ValidationError):
            validate_image_size(file)


class ValidateResumeFileTests(TestCase):
    def test_within_limit_and_valid_pdf_passes(self):
        # settings.MAX_RESUME_UPLOAD_SIZE_MB default is 5MB.
        file = SimpleUploadedFile("resume.pdf", VALID_PDF_BYTES)
        validate_resume_file(file)  # no exception

    def test_over_limit_raises_before_mime_check(self):
        file = _FakeFile(size=6 * 1024 * 1024, name="resume.pdf")
        with self.assertRaises(ValidationError):
            validate_resume_file(file)

    def test_non_pdf_extension_raises_before_mime_check(self):
        file = _FakeFile(size=1024, name="resume.docx")
        with self.assertRaises(ValidationError):
            validate_resume_file(file)

    def test_non_pdf_content_with_pdf_extension_raises(self):
        """SEC-06: a renamed executable with a spoofed .pdf extension and a
        spoofed client content_type must still be rejected by real content."""
        file = SimpleUploadedFile("malicious.pdf", EXE_BYTES, content_type="application/pdf")
        with self.assertRaises(ValidationError):
            validate_resume_file(file)

    def test_empty_file_raises(self):
        file = SimpleUploadedFile("empty.pdf", b"")
        with self.assertRaises(ValidationError):
            validate_resume_file(file)
