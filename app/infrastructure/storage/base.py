"""
infrastructure/storage/base.py — Storage interface.

Abstract base class / protocol for storage implementations.
"""

from typing import Protocol


class StorageInterface(Protocol):
    """
    Protocol for storage implementations.
    
    Any storage implementation must provide these methods.
    Allows easy swapping between local, S3, etc.
    """
    
    def save(self, file_obj, base_filename: str = None) -> str:
        """
        Save uploaded file.
        
        Args:
            file_obj: File-like object
            base_filename: Optional base filename
            
        Returns:
            Saved filename
        """
        ...
    
    def delete(self, filename: str) -> None:
        """
        Delete a file.
        
        Args:
            filename: Filename to delete
        """
        ...
    
    def exists(self, filename: str) -> bool:
        """
        Check if file exists.
        
        Args:
            filename: Filename to check
            
        Returns:
            True if file exists
        """
        ...
    
    def get_path(self, filename: str) -> str:
        """
        Get full path for a filename.
        
        Args:
            filename: Filename
            
        Returns:
            Full path or URL
        """
        ...