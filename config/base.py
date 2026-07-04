"""
config/base.py — Base configuration.

Shared defaults for all environments.
"""

import os
import secrets
import tempfile


class BaseConfig:
    """Base configuration with shared defaults."""
    
    # ── Security ──────────────────────────────────────────────────────────
    _secret_key = os.environ.get('SECRET_KEY')
    if not _secret_key:
        import warnings
        warnings.warn(
            "SECRET_KEY environment variable is not set. "
            "A random key will be used — all sessions will be lost on restart "
            "and will not work across multiple workers. "
            "Set SECRET_KEY in your environment before deploying.",
            stacklevel=2,
        )
        _secret_key = secrets.token_hex(32)
    
    SECRET_KEY = _secret_key
    
    # ── Database ──────────────────────────────────────────────────────────
    _base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _db_path = os.path.join(_base_dir, 'instance', 'database.db').replace('\\', '/')
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        f'sqlite:///{_db_path}'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False
    
    # ── Uploads ───────────────────────────────────────────────────────────
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    
    # ── Paths (resolved at runtime in create_app) ─────────────────────────
    UPLOAD_FOLDER = ''
    OUTPUT_FOLDER = ''
    CONTENT_FOLDER = ''  # For intermediate latex/pdf files
    
    # ── Flask-Login ───────────────────────────────────────────────────────
    REMEMBER_COOKIE_DURATION = 2592000  # 30 days in seconds
    # m-11: SECURE flags default to False so local HTTP dev works out of the box.
    # production.py overrides both to True for HTTPS deployments.
    REMEMBER_COOKIE_SECURE = False
    REMEMBER_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # ── Rate Limiting ─────────────────────────────────────────────────────
    RATELIMIT_STORAGE_URL = "memory://"
    
    # ── PDF Generation ────────────────────────────────────────────────────
    # m-10: Use cross-platform temp dir instead of hardcoded '/tmp/scriptex_pdf'.
    PDF_TEMP_DIR = os.path.join(tempfile.gettempdir(), 'scriptex_pdf')
    PDFLATEX_TIMEOUT = int(os.environ.get('PDFLATEX_TIMEOUT', 60))
    PANDOC_PATH = 'pandoc'  # Can override with full path
    PDFLATEX_PATH = 'pdflatex'  # Can override with full path
    PDF_STRICT_VALIDATION = True  # Block PDF generation on invalid data
    
    # ── Access Control ────────────────────────────────────────────────────
    # Set TEACHER_REG_CODE to a non-empty secret string to restrict teacher
    # registration.  Anyone who enters the correct code during sign-up receives
    # the 'teacher' role and can create journals.  Leave empty (default) to
    # grant teacher role to all registrations (backwards-compatible).
    TEACHER_REG_CODE = os.environ.get('TEACHER_REG_CODE', '')

    # Set to a domain like 'college.edu' to whitelist registrations. Leave empty
    # to allow any email domain.
    ALLOWED_EMAIL_DOMAIN = os.environ.get('ALLOWED_EMAIL_DOMAIN', '')

    # ── Logging ───────────────────────────────────────────────────────────
    LOG_LEVEL = 'INFO'
    LOG_FILE = 'logs/app.log'
    LOG_MAX_BYTES = 10 * 1024 * 1024  # 10 MB
    LOG_BACKUP_COUNT = 5
