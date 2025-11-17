"""
Custom Flask Request class to handle large file uploads efficiently.

This module provides a custom Request class that overrides the file upload
handling to write files directly to the storage directory instead of /tmp.
This allows us to use os.rename() instead of copying, which is much faster
for large files and avoids client timeouts.

See: https://pagure.io/copr/copr/issue/2284
"""
import os
import tempfile
from werkzeug.wrappers import Request as WerkzeugRequest


class StorageRequest(WerkzeugRequest):
    """
    Custom Request class that stores uploaded files directly in STORAGE_DIR.

    By default, Werkzeug stores uploaded files in /tmp (often tmpfs). For large
    files (4GB+), copying from tmpfs to the final storage location can take
    several seconds and cause client timeouts.

    This class overrides _get_file_stream() to use NamedTemporaryFile in
    STORAGE_DIR, allowing us to use os.rename() instead of copying.
    """

    def _get_file_stream(self, total_content_length, content_type, filename=None,
                         content_length=None):
        """
        Override to use NamedTemporaryFile in STORAGE_DIR instead of /tmp.

        This allows files to be uploaded directly to the storage filesystem,
        enabling zero-copy moves (os.rename) instead of expensive copies.
        """
        # Import here to avoid circular imports
        from coprs import app

        # Get the storage directory from config
        storage_dir = app.config.get("STORAGE_DIR", "/var/lib/copr/data/srpm_storage")
        
        # Ensure the storage directory exists
        if not os.path.exists(storage_dir):
            try:
                os.makedirs(storage_dir, mode=0o755, exist_ok=True)
            except OSError:
                # If we can't create the directory, fall back to default behavior
                return super()._get_file_stream(
                    total_content_length, content_type, filename, content_length
                )

        # Use NamedTemporaryFile in the storage directory
        # delete=False because we'll manage the file lifecycle ourselves
        return tempfile.NamedTemporaryFile(
            mode='wb+',
            dir=storage_dir,
            delete=False,
            prefix='upload_',
            suffix='.tmp'
        )

