"""
app/schemas/academic.py — Academic structure schemas.

Validation for Program, Semester, and Subject creation/updates.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.core.validators import validate_semester_number


class ProgramSchema(BaseModel):
    """Program creation/update validation."""
    
    name: str = Field(..., min_length=1, max_length=200)
    
    @field_validator('name')
    @classmethod
    def normalize_name(cls, v: str) -> str:
        """Trim whitespace and validate non-empty."""
        v = v.strip()
        if not v:
            raise ValueError('Program name cannot be empty')
        return v
    
    class Config:
        str_strip_whitespace = True


class SemesterSchema(BaseModel):
    """Semester creation validation."""
    
    number: int = Field(..., ge=1, le=12)
    program_id: int = Field(..., gt=0)
    
    @field_validator('number')
    @classmethod
    def validate_semester_range(cls, v: int) -> int:
        """Validate semester number is in valid range."""
        is_valid, error = validate_semester_number(v)
        if not is_valid:
            raise ValueError(error)
        return v
    
    class Config:
        str_strip_whitespace = True


class SubjectSchema(BaseModel):
    """Subject creation/update validation."""
    
    name: str = Field(..., min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=50)
    semester_id: int = Field(..., gt=0)
    
    @field_validator('name')
    @classmethod
    def normalize_name(cls, v: str) -> str:
        """Trim whitespace and validate non-empty."""
        v = v.strip()
        if not v:
            raise ValueError('Subject name cannot be empty')
        return v
    
    @field_validator('code')
    @classmethod
    def normalize_code(cls, v: Optional[str]) -> Optional[str]:
        """Normalize code or return None."""
        if v:
            v = v.strip()
            return v if v else None
        return None
    
    class Config:
        str_strip_whitespace = True

