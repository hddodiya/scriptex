"""
app/schemas/journal.py — Journal schemas.

Validation for journal creation, updates, and collaboration.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class CreateJournalSchema(BaseModel):
    """Journal creation validation."""
    
    title: str = Field(..., min_length=1, max_length=300, alias='journal_title')
    subject_id: Optional[int] = Field(None, gt=0)
    program_id: Optional[int] = Field(None, gt=0)
    semester_id: Optional[int] = Field(None, gt=0)
    
    # For cascading creation
    program_name: Optional[str] = Field(None, max_length=200)
    semester_number: Optional[int] = Field(None, ge=1, le=12)
    subject_name: Optional[str] = Field(None, max_length=200)
    subject_code: Optional[str] = Field(None, max_length=50)
    
    @field_validator('title')
    @classmethod
    def validate_title(cls, v: str) -> str:
        """Trim and validate title."""
        v = v.strip()
        if not v:
            raise ValueError('Journal title is required')
        return v
    
    class Config:
        str_strip_whitespace = True
        populate_by_name = True


class AddCollaboratorSchema(BaseModel):
    """Add collaborator by email validation."""

    collaborator_email: str = Field(..., max_length=200)

    @field_validator('collaborator_email')
    @classmethod
    def normalize_email(cls, v: str) -> str:
        """Normalise and validate email."""
        import re
        v = v.strip().lower()
        if not re.match(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$', v):
            raise ValueError('Enter a valid email address')
        return v

    class Config:
        str_strip_whitespace = True


class ReorderExperimentsSchema(BaseModel):
    """Experiment reordering validation."""
    
    order: list[int] = Field(..., min_length=1)
    
    @field_validator('order')
    @classmethod
    def validate_order(cls, v: list[int]) -> list[int]:
        """Validate all IDs are positive and unique."""
        if not v:
            raise ValueError('Order list cannot be empty')
        
        if len(v) != len(set(v)):
            raise ValueError('Order list contains duplicate IDs')
        
        if any(id < 1 for id in v):
            raise ValueError('All experiment IDs must be positive')
        
        return v
