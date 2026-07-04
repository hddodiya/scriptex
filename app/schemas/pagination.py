"""
app/schemas/pagination.py — Generic pagination response schema.

Used by service layer and API responses to return consistent
paginated data structures across the application.
"""

import math
from typing import List, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar('T')


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper."""

    items: List[T]
    total: int
    page: int
    per_page: int
    total_pages: int
    has_next: bool
    has_prev: bool

    @classmethod
    def build(cls, items: list, total: int, page: int, per_page: int) -> 'PaginatedResponse':
        """
        Convenience constructor — calculates derived fields automatically.

        Args:
            items:    The records for the current page.
            total:    Total number of records across all pages.
            page:     Current page number (1-indexed).
            per_page: Maximum records per page.
        """
        total_pages = math.ceil(total / per_page) if total > 0 else 1
        return cls(
            items=items,
            total=total,
            page=page,
            per_page=per_page,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_prev=page > 1,
        )
