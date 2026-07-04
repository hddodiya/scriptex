"""
app/core/exceptions.py — Custom exception hierarchy.

All business logic exceptions inherit from ScriptexError.
This makes error handling consistent across the application.
"""


class ScriptexError(Exception):
    """Base exception for all Scriptex errors."""
    
    def __init__(self, message: str, details: dict = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)


# ── Authentication & Authorization ────────────────────────────────────────
class AuthenticationError(ScriptexError):
    """Raised when authentication fails."""
    pass


class AuthorizationError(ScriptexError):
    """Raised when user lacks permission for an action."""
    pass


# ── Validation Errors ─────────────────────────────────────────────────────
class ValidationError(ScriptexError):
    """Raised when input validation fails."""
    pass


class FileValidationError(ValidationError):
    """Raised when uploaded file validation fails."""
    pass


# ── Resource Errors ───────────────────────────────────────────────────────
class ResourceNotFoundError(ScriptexError):
    """Raised when a requested resource doesn't exist."""
    
    def __init__(self, resource_type: str, resource_id: int = None):
        self.resource_type = resource_type
        self.resource_id = resource_id
        # M-04: Do NOT include the internal ID in the user-visible message;
        # it leaks database primary keys and aids enumeration attacks.
        msg = f"{resource_type} not found"
        super().__init__(msg, {"resource_type": resource_type, "resource_id": resource_id})


class ResourceConflictError(ScriptexError):
    """Raised when resource creation conflicts with existing data."""
    pass


# ── Service Errors ────────────────────────────────────────────────────────
class JournalServiceError(ScriptexError):
    """Raised when journal operations fail."""
    pass


class ExperimentServiceError(ScriptexError):
    """Raised when experiment operations fail."""
    pass


class PDFGenerationError(ScriptexError):
    """Raised when PDF generation fails."""
    
    def __init__(self, message: str, latex_log: str = None):
        self.latex_log = latex_log
        super().__init__(message, {"latex_log": latex_log})


# ── Storage Errors ────────────────────────────────────────────────────────
class StorageError(ScriptexError):
    """Raised when file storage operations fail."""
    pass


class StorageFileNotFoundError(StorageError):
    """Raised when a file doesn't exist in storage.

    m-08: Named StorageFileNotFoundError (not FileNotFoundError) to avoid
    shadowing Python's built-in FileNotFoundError exception class.
    """
    pass


class StorageQuotaExceededError(StorageError):
    """Raised when storage quota is exceeded."""
    pass
