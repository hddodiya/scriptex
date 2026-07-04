"""
app/schemas/auth.py — Authentication schemas.

Pydantic models for validating login and registration input.
"""

import re
from typing import Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from app.core.validators import validate_username, validate_password

_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")


class LoginSchema(BaseModel):
    """Login form validation."""

    username: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=1)
    remember: bool = False

    @field_validator("username")
    @classmethod
    def normalize_username(cls, v: str) -> str:
        """Normalize username to lowercase."""
        return v.strip().lower()

    class Config:
        str_strip_whitespace = True


class RegisterSchema(BaseModel):
    """Registration form validation."""

    username: str = Field(..., min_length=3, max_length=80)
    email: str = Field(..., max_length=200)
    password: str = Field(..., min_length=6)
    confirm: str = Field(..., min_length=6, alias="confirm_password")
    teacher_code: Optional[str] = Field(None)

    @field_validator("username")
    @classmethod
    def validate_username_format(cls, v: str) -> str:
        """Validate and normalize username."""
        v = v.strip().lower()
        is_valid, error = validate_username(v)
        if not is_valid:
            raise ValueError(error)
        return v

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        """Validate and normalise email address format."""
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("Enter a valid email address")
        return v

    @field_validator("teacher_code", mode="before")
    @classmethod
    def blank_to_none(cls, v) -> Optional[str]:
        """Treat empty strings as absent."""
        if v is None or str(v).strip() == "":
            return None
        return str(v).strip()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """Validate password strength."""
        is_valid, error = validate_password(v)
        if not is_valid:
            raise ValueError(error)
        return v

    @model_validator(mode="after")
    def passwords_match(self):
        """Ensure password and confirmation match."""
        if self.password != self.confirm:
            raise ValueError("Passwords do not match")
        return self

    class Config:
        str_strip_whitespace = True
        populate_by_name = True  # Allow both 'confirm' and 'confirm_password'
