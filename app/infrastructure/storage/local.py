"""infrastructure/storage/local.py — Local filesystem storage.

Handles file uploads and deletions on local disk.
"""

from __future__ import annotations

import os
import uuid

from werkzeug.utils import secure_filename

from app.core import (
    FileNotFoundError as FileNotFoundStorageError,
    StorageError,
    sanitize_filename,
)
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class LocalFileStorage:
    """Local filesystem storage handler.

    Stores files in a configured upload directory.
    """

    def __init__(
        self,
        upload_folder: str,
        allowed_extensions: set[str] | None = None,
        max_file_size: int = 10 * 1024 * 1024,
    ) -> None:
        """Initialize local storage.

        Args:
            upload_folder: Path to upload directory.
            allowed_extensions: Set of allowed file extensions.
            max_file_size: Maximum file size in bytes.
        """
        self.upload_folder = upload_folder
        self.allowed_extensions = allowed_extensions or {
            "png", "jpg", "jpeg", "gif", "webp"
        }
        self.max_file_size = max_file_size
        self._upload_folder_abs = os.path.realpath(upload_folder)
        os.makedirs(upload_folder, exist_ok=True)
    
    def save(self, file_obj: object, base_filename: str | None = None) -> str:
        """Save an uploaded file.

        Args:
            file_obj: File-like object (e.g., ``request.files['image']``).
            base_filename: Optional base filename (extension preserved).

        Returns:
            Saved filename.

        Raises:
            StorageError: If the file is invalid or saving fails.
        """
        if not file_obj or not hasattr(file_obj, "filename"):
            raise StorageError("Invalid file object.")

        original_filename = file_obj.filename
        if not original_filename:
            raise StorageError("File has no filename.")

        if not self._allowed_file(original_filename):
            ext = self._get_extension(original_filename)
            raise StorageError(
                f"File type .{ext} not allowed. "
                f"Allowed types: {', '.join(self.allowed_extensions)}"
            )

        ext = self._get_extension(original_filename)
        if base_filename:
            safe_base = sanitize_filename(base_filename)
            filename = f"{safe_base}_{uuid.uuid4().hex[:8]}.{ext}"
        else:
            filename = f"{uuid.uuid4().hex}.{ext}"

        # Enforce size limit before touching the filesystem.
        try:
            file_obj.seek(0, os.SEEK_END)
            size = file_obj.tell()
            file_obj.seek(0)
        except Exception as exc:
            raise StorageError(f"Could not determine file size: {exc}") from exc

        if size > self.max_file_size:
            raise StorageError(
                f"File size {size} bytes exceeds the {self.max_file_size}-byte limit."
            )

        try:
            filepath = os.path.join(self.upload_folder, filename)
            file_obj.save(filepath)
            return filename
        except Exception as exc:
            raise StorageError(f"Failed to save file: {exc}") from exc
    
    def delete(self, filename: str) -> None:
        """Delete a file (idempotent — silently ignores missing files)."""
        if not filename:
            return

        filepath = self._safe_path(filename)
        if filepath is None:
            logger.error("Path traversal attempt blocked", extra={"file": filename})
            return

        try:
            os.remove(filepath)
        except FileNotFoundError:
            logger.info("File already deleted", extra={"file": filename})
        except PermissionError as exc:
            logger.error("Permission denied deleting file", extra={"file": filename, "error": str(exc)})
        except OSError as exc:
            logger.warning("File deletion failed", extra={"file": filename, "error": str(exc)})
    
    def exists(self, filename: str) -> bool:
        """Return ``True`` if *filename* exists in the upload folder."""
        if not filename:
            return False
        filepath = self._safe_path(filename)
        return filepath is not None and os.path.exists(filepath)
    
    def get_path(self, filename: str) -> str:
        """Return the full filesystem path for *filename*.

        Raises:
            FileNotFoundStorageError: If the file does not exist.
        """
        if not filename:
            raise FileNotFoundStorageError("No filename provided.")

        filepath = self._safe_path(filename)
        if filepath is None:
            raise FileNotFoundStorageError(f"Invalid filename: {filename}")

        if not os.path.exists(filepath):
            raise FileNotFoundStorageError(f"File not found: {filename}")

        return filepath
    
    def get_size(self, filename: str) -> int:
        """Return the file size in bytes.

        Raises:
            FileNotFoundStorageError: If the file does not exist.
        """
        return os.path.getsize(self.get_path(filename))
    
    def _safe_path(self, filename: str) -> str | None:
        """Resolve *filename* under the upload folder; return ``None`` on traversal."""
        candidate = os.path.realpath(os.path.join(self.upload_folder, filename))
        if not candidate.startswith(self._upload_folder_abs + os.sep) and candidate != self._upload_folder_abs:
            return None
        return candidate

    def _allowed_file(self, filename: str) -> bool:
        """Return ``True`` if the file extension is in the allow-list."""
        return self._get_extension(filename) in self.allowed_extensions

    @staticmethod
    def _get_extension(filename: str) -> str:
        """Return the lowercase file extension without the leading dot."""
        if "." not in filename:
            return ""
        return filename.rsplit(".", 1)[1].lower()
    
    def list_files(self) -> list[str]:
        """Return a list of filenames in the upload directory."""
        try:
            return [
                f for f in os.listdir(self.upload_folder)
                if os.path.isfile(os.path.join(self.upload_folder, f))
            ]
        except OSError:
            return []

    def clear_all(self) -> int:
        """Delete **all** files in the upload directory. Destructive!"""
        files = self.list_files()
        for filename in files:
            self.delete(filename)
        return len(files)