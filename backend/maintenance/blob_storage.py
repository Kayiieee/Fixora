from django.core.files.base import ContentFile
from vercel.blob import BlobError, BlobNotFoundError, sync


class PrivateBlobEvidenceStorage:
    def open(self, name, mode="rb"):
        try:
            result = sync.get_blob(name, access="private")
        except BlobNotFoundError as error:
            raise FileNotFoundError(name) from error
        return ContentFile(result.body, name=name)

    def save(self, name, content):
        try:
            saved = sync.put_blob(name, content.read(), access="private", content_type="image/jpeg")
        except BlobError as error:
            raise OSError("Unable to save private maintenance evidence.") from error
        return saved.pathname

    def save_preview(self, name, content):
        try:
            sync.put_blob(name, content, access="private", content_type="image/jpeg", allow_overwrite=True)
        except BlobError as error:
            raise OSError("Unable to cache a maintenance evidence preview.") from error

    def delete(self, name):
        try:
            sync.delete_blob(name)
        except BlobError as error:
            raise OSError("Unable to delete private maintenance evidence.") from error
