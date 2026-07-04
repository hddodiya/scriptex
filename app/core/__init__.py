"""
app/core — Core utilities package.

Framework-independent utilities for exceptions, security, and validation.
"""

from .exceptions import (
    ScriptexError,
    AuthenticationError,
    AuthorizationError,
    ValidationError,
    FileValidationError,
    ResourceNotFoundError,
    ResourceConflictError,
    JournalServiceError,
    ExperimentServiceError,
    PDFGenerationError,
    StorageError,
    StorageFileNotFoundError,
    StorageQuotaExceededError,
)

# m-08: backward-compat alias so any existing `from app.core import FileNotFoundError`
# continues to work while the codebase migrates to StorageFileNotFoundError.
FileNotFoundError = StorageFileNotFoundError  # noqa: A001

from .security import (
    hash_password,
    verify_password,
    escape_latex,
    escape_latex_smart,
    sanitize_latex_raw,
    sanitize_markdown,
    sanitize_filename,
    unicode_to_latex,
)

from .validators import (
    validate_username,
    validate_password,
    validate_json_field,
    validate_integer_range,
    validate_semester_number,
)

__all__ = [
    # Exceptions
    'ScriptexError',
    'AuthenticationError',
    'AuthorizationError',
    'ValidationError',
    'FileValidationError',
    'ResourceNotFoundError',
    'ResourceConflictError',
    'JournalServiceError',
    'ExperimentServiceError',
    'PDFGenerationError',
    'StorageError',
    'StorageFileNotFoundError',
    'FileNotFoundError',          # backward-compat alias
    'StorageQuotaExceededError',
    # Security
    'hash_password',
    'verify_password',
    'escape_latex',
    'escape_latex_smart',
    'sanitize_latex_raw',
    'sanitize_markdown',
    'sanitize_filename',
    'unicode_to_latex',
    # Validators
    'validate_username',
    'validate_password',
    'validate_json_field',
    'validate_integer_range',
    'validate_semester_number',
]