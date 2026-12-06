from io import BytesIO
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from PIL import Image, ImageOps
from rest_framework.exceptions import ValidationError

MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTO_PIXELS = 16_000_000


def evidence_storage():
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


def prepare_photo(upload):
    if not 0 < upload.size <= MAX_PHOTO_BYTES:
        raise ValidationError("Select a photo no larger than 5 MB.")
    try:
        with Image.open(upload, formats=("JPEG", "PNG")) as image:
            if image.width * image.height > MAX_PHOTO_PIXELS or getattr(image, "n_frames", 1) != 1:
                raise ValidationError("Select a single JPEG or PNG image up to 16 megapixels.")
            # Apply the camera orientation before stripping all uploaded metadata.
            corrected = ImageOps.exif_transpose(image).convert("RGB")
            clean_image = Image.new("RGB", corrected.size)
            clean_image.paste(corrected)
            output = BytesIO()
            clean_image.save(output, format="JPEG", quality=88)
    except (OSError, Image.DecompressionBombError, SyntaxError, ValueError):
        raise ValidationError("Select a readable JPEG or PNG image.") from None
    if output.tell() > MAX_PHOTO_BYTES:
        raise ValidationError("The processed photo is too large. Choose a smaller image.")
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.jpg")
