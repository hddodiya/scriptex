"""
infrastructure/storage — File storage abstraction.

Provides a clean interface for file storage operations.
Supports local filesystem and can be extended for S3, etc.
"""

from .base import StorageInterface
from .local import LocalFileStorage

__all__ = [
    'StorageInterface',
    'LocalFileStorage',
]