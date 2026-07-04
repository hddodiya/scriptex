"""app/services/auth_service.py — Authentication service.

Framework-free authentication logic. No Flask dependencies.
"""

from __future__ import annotations

from typing import Optional

from app.models import User
from app.repositories import UserRepository
from app.schemas import LoginSchema, RegisterSchema
from app.core import (
    AuthenticationError,
    ResourceConflictError,
    ValidationError,
)


class AuthService:
    """
    Authentication service.
    
    Handles user registration, login, and password management.
    Framework-independent - can be used in Flask routes, CLI, or tests.
    """
    
    def __init__(self, user_repo: Optional[UserRepository] = None):
        """
        Initialize auth service.
        
        Args:
            user_repo: User repository (defaults to new instance)
        """
        self.user_repo = user_repo or UserRepository()
    
    def register(self, data: RegisterSchema, role: str = 'teacher') -> User:
        """
        Register a new user.
        
        Args:
            data: Validated registration data
            role: 'teacher' or 'student' (determined by route from teacher_code)
            
        Returns:
            Created user
            
        Raises:
            ResourceConflictError: If username or email already exists
        """
        # Check if username is already taken
        if self.user_repo.username_exists(data.username):
            raise ResourceConflictError(
                f'Username "{data.username}" is already taken. Please choose another.'
            )
        
        # Check if email is already registered
        if data.email and self.user_repo.email_exists(data.email):
            raise ResourceConflictError(
                f'An account with that email address already exists.'
            )
        
        # Create user
        user = self.user_repo.create_user(
            data.username, data.password,
            email=data.email, role=role,
        )
        self.user_repo.commit()
        
        return user
    
    def login(self, data: LoginSchema) -> User:
        """
        Authenticate user with username and password.
        
        Args:
            data: Validated login data
            
        Returns:
            Authenticated user
            
        Raises:
            AuthenticationError: If credentials are invalid
        """
        user = self.user_repo.authenticate(data.username, data.password)
        
        if not user:
            raise AuthenticationError('Invalid username or password.')
        
        return user
    
    def get_user_by_id(self, user_id: int) -> Optional[User]:
        """
        Get user by ID.
        
        Args:
            user_id: User ID
            
        Returns:
            User or None if not found
        """
        return self.user_repo.get(user_id)
    
    def get_user_by_username(self, username: str) -> Optional[User]:
        """
        Get user by username.
        
        Args:
            username: Username
            
        Returns:
            User or None if not found
        """
        return self.user_repo.find_by_username(username)
    