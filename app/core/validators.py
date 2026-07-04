"""
app/core/validators.py — Custom validation functions.

Framework-independent validation logic used by Pydantic schemas
and business logic.
"""

import json
import re
from typing import Optional


def validate_username(username: str) -> tuple[bool, Optional[str]]:
    """
    Validate username format.
    
    Rules:
    - 3-80 characters
    - Alphanumeric, underscores, hyphens only
    - Must start with alphanumeric
    
    Args:
        username: Username to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not username:
        return False, "Username is required"
    
    if len(username) < 3:
        return False, "Username must be at least 3 characters"
    
    if len(username) > 80:
        return False, "Username must be at most 80 characters"
    
    if not re.match(r'^[a-zA-Z0-9][a-zA-Z0-9_-]*$', username):
        return False, "Username must start with letter/number and contain only letters, numbers, underscores, hyphens"
    
    return True, None


def validate_password(password: str) -> tuple[bool, Optional[str]]:
    """
    Validate password strength.
    
    Rules:
    - At least 6 characters
    - At most 128 characters (bcrypt/scrypt scale with length; excessively
      long passwords can be used for CPU-exhaustion DoS attacks)
    
    Args:
        password: Password to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not password:
        return False, "Password is required"
    
    if len(password) < 6:
        return False, "Password must be at least 6 characters"

    if len(password) > 128:
        return False, "Password must be at most 128 characters"
    
    return True, None


def validate_json_field(json_str: str) -> tuple[bool, Optional[str]]:
    """
    Validate that a string is valid JSON.
    
    Args:
        json_str: JSON string to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not json_str:
        return True, None  # Empty is valid (will default to [])
    
    try:
        json.loads(json_str)
        return True, None
    except (ValueError, TypeError) as e:
        return False, f"Invalid JSON format: {e}"


def validate_integer_range(value: int, min_val: int, max_val: int, field_name: str = "Value") -> tuple[bool, Optional[str]]:
    """
    Validate integer is within range.
    
    Args:
        value: Integer to validate
        min_val: Minimum allowed value (inclusive)
        max_val: Maximum allowed value (inclusive)
        field_name: Name of field for error message
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if value < min_val or value > max_val:
        return False, f"{field_name} must be between {min_val} and {max_val}"
    
    return True, None


def validate_semester_number(semester: int) -> tuple[bool, Optional[str]]:
    """
    Validate semester number.
    
    Args:
        semester: Semester number
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    return validate_integer_range(semester, 1, 12, "Semester")



