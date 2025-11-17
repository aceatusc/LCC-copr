"""
Custom Flask Request class for zero-copy file uploads.

This module provides a custom Request class that writes uploaded files directly
to the storage directory instead of /tmp, enabling zero-copy uploads for large
SRPM files by using os.rename() instead of copying.
"""

import os
import tempfile
from werkzeug.wrappers import Request as WerkzeugRequest


class ZeroCopyRequest(WerkzeugRequest):
    """
    Custom Request class that writes uploaded files directly to storage directory.
    
    This eliminates the need to copy files from /tmp (tmpfs) to storage, which
    can take several seconds for large files and cause client timeouts.
    
    The key insight is that by setting the temporary directory to the storage
    directory and using NamedTemporaryFile, we can write files directly to their
    final destination filesystem, then use os.rename() (which is atomic and
    instant on the same filesystem) instead of copying.
    """
    
    def _get_file_stream(self, total_content_length, filename, content_type=None,
                        content_length=None):
        """
        Override to use NamedTemporaryFile in the storage directory.
        
        This ensures files are written directly to the target filesystem,
        allowing us to use os.rename() instead of copying later.
        """
        # Get storage directory from Flask config
        storage_dir = None
        try:
            import flask
            if flask.has_app_context():
                storage_dir = flask.current_app.config.get("STORAGE_DIR")
                # Check if zero-copy uploads are enabled
                if not flask.current_app.config.get("ENABLE_ZERO_COPY_UPLOADS", True):
                    # Feature disabled, use default behavior
                    return super()._get_file_stream(
                        total_content_length, filename, content_type, content_length
                    )
        except (ImportError, RuntimeError):
            # Fallback if app context is not available
            pass
        
        # If storage_dir is configured and exists, use it for temp files
        if storage_dir and os.path.exists(storage_dir):
            # Create a subdirectory for temporary uploads
            temp_upload_dir = os.path.join(storage_dir, '.tmp_uploads')
            try:
                os.makedirs(temp_upload_dir, mode=0o700, exist_ok=True)
            except OSError:
                # If we can't create the temp directory, fall back to default
                temp_upload_dir = None
        else:
            temp_upload_dir = None
        
        # Use NamedTemporaryFile instead of SpooledTemporaryFile
        # This allows us to rename the file later instead of copying
        if temp_upload_dir:
            # Write directly to storage filesystem
            return tempfile.NamedTemporaryFile(
                mode='wb+',
                dir=temp_upload_dir,
                delete=False,  # Don't auto-delete, we'll handle it
                prefix='upload_',
                suffix='.tmp'
            )
        else:
            # Fallback to default behavior if storage_dir not available
            return super()._get_file_stream(
                total_content_length, filename, content_type, content_length
            )

