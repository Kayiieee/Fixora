from contextlib import suppress
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from PIL import Image, ImageOps
from rest_framework.exceptions import ValidationError

MAX_PHOTO_PIXELS = 16_000_000
PREVIEW_SIZE = (480, 360)
VERCEL_PHOTO_LIMIT_MB = 4


def evidence_storage():
    if settings.VERCEL_HOSTING:
        from .blob_storage import PrivateBlobEvidenceStorage

        return PrivateBlobEvidenceStorage()
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


def open_evidence_preview(storage, storage_key):
    digest = sha256(storage_key.encode("utf-8")).hexdigest()
    preview_key = f"previews/v1/{digest[:2]}/{digest}.jpg"
    with storage.open(storage_key, "rb") as original:
        try:
            return storage.open(preview_key, "rb")
        except OSError:
            pass

        try:
            with Image.open(original, formats=("JPEG", "PNG")) as image:
                if image.width * image.height > MAX_PHOTO_PIXELS or getattr(image, "n_frames", 1) != 1:
                    raise ValueError("Evidence exceeds preview limits.")
                # JPEG can decode at reduced resolution before applying orientation.
                image.draft("RGB", (max(PREVIEW_SIZE),) * 2)
                preview = ImageOps.exif_transpose(image).convert("RGB")
                preview.thumbnail(PREVIEW_SIZE, Image.Resampling.LANCZOS)
                output = BytesIO()
                preview.save(output, format="JPEG", quality=74, optimize=True)
        except (OSError, Image.DecompressionBombError, SyntaxError, ValueError) as error:
            raise FileNotFoundError("Evidence preview is unavailable.") from error

    content = output.getvalue()
    if isinstance(storage, FileSystemStorage):
        _cache_preview(Path(storage.path(preview_key)), content)
    else:
        with suppress(OSError):
            storage.save_preview(preview_key, content)
    return ContentFile(content, name="evidence-preview.jpg")


def _cache_preview(path, content):
    temporary_path = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Publish complete files so concurrent requests never see a partial JPEG.
        with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(content)
        temporary_path.replace(path)
    except OSError:
        # The generated preview can still be served if the cache is unwritable.
        pass
    finally:
        if temporary_path is not None:
            with suppress(OSError):
                temporary_path.unlink(missing_ok=True)


def prepare_photo(upload):
    limit_mb = VERCEL_PHOTO_LIMIT_MB if settings.VERCEL_HOSTING else 5
    limit_bytes = limit_mb * 1024 * 1024
    if not 0 < upload.size <= limit_bytes:
        raise ValidationError(f"Select a photo no larger than {limit_mb} MB.")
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
    if output.tell() > limit_bytes:
        raise ValidationError("The processed photo is too large. Choose a smaller image.")
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.jpg")
