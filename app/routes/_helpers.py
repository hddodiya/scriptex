"""app/routes/_helpers.py - Shared route-level utilities.

Extracted into a standalone module so blueprints can import these helpers
without triggering a circular import through app/routes/__init__.py.
"""

from urllib.parse import urlparse

from flask import current_app, request, url_for

from app.infrastructure import LocalFileStorage


def _safe_referrer(fallback="journals.index"):
    """Return the Referer URL only when it points to this server.

    Accepts same-origin absolute URLs and plain relative paths.
    External URLs are replaced by fallback to prevent open-redirect (M-03).
    """
    ref = request.referrer
    if ref:
        parsed = urlparse(ref)
        if not parsed.scheme and not parsed.netloc and parsed.path.startswith("/"):
            return ref
        if parsed.netloc == request.host:
            return ref
    return url_for(fallback)


def _build_storage():
    """Create a LocalFileStorage wired to the current app config."""
    return LocalFileStorage(
        upload_folder=current_app.config["UPLOAD_FOLDER"],
        allowed_extensions=current_app.config.get(
            "ALLOWED_EXTENSIONS", {"png", "jpg", "jpeg", "gif", "webp"},
        ),
        max_file_size=current_app.config.get("MAX_CONTENT_LENGTH", 10 * 1024 * 1024),
    )
