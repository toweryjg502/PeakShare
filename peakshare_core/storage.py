from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

import cloudinary
import cloudinary.api
import cloudinary.uploader
import requests
from django.core.files import File
from django.core.files.storage import Storage


class CloudinaryImageStorage(Storage):
    """Store Django ImageField files in Cloudinary's image delivery service."""

    def _save(self, name, content):
        path = PurePosixPath(name)
        folder = '' if str(path.parent) == '.' else str(path.parent)
        public_id = f'{path.stem}-{uuid4().hex}'
        upload = getattr(content, 'file', content)
        if hasattr(upload, 'seek'):
            upload.seek(0)

        result = cloudinary.uploader.upload(
            upload,
            folder=folder,
            public_id=public_id,
            overwrite=False,
            unique_filename=False,
            resource_type='image',
        )
        saved_path = PurePosixPath(result['public_id'])
        return f'{saved_path.as_posix()}.{result["format"]}'

    def _open(self, name, mode='rb'):
        if mode not in ('rb', 'r'):
            raise ValueError('Cloudinary images are read-only through Django storage.')
        response = requests.get(self.url(name), timeout=20)
        response.raise_for_status()
        return File(BytesIO(response.content), name=name)

    def delete(self, name):
        path = PurePosixPath(name)
        public_id = path.with_suffix('').as_posix()
        cloudinary.uploader.destroy(
            public_id, invalidate=True, resource_type='image'
        )

    def exists(self, name):
        # The UUID added on save prevents name collisions without an API lookup.
        return False

    def url(self, name):
        path = PurePosixPath(name)
        public_id = path.with_suffix('').as_posix()
        image_format = path.suffix.lstrip('.') or None
        return cloudinary.CloudinaryImage(public_id).build_url(
            format=image_format, secure=True
        )

    def size(self, name):
        path = PurePosixPath(name)
        public_id = path.with_suffix('').as_posix()
        resource = cloudinary.api.resource(public_id, resource_type='image')
        return resource.get('bytes', 0)
