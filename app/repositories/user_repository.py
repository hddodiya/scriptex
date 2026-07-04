"""
app/repositories/user_repository.py — User data access.

Repository for User model operations.
"""

from typing import Optional
from sqlalchemy.orm import Session
from app.models import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Repository for User operations."""
    
    def __init__(self, session: Session = None):
        super().__init__(User, session)
    
    def find_by_email(self, email: str) -> Optional['User']:
        """
        Find user by email address (case-insensitive).

        Args:
            email: Email address to search for

        Returns:
            User or None if not found
        """
        return self.first(email=email.strip().lower())

    def email_exists(self, email: str) -> bool:
        """Check if an email address is already registered."""
        return self.find_by_email(email) is not None

    def find_by_username(self, username: str) -> Optional['User']:
        """
        Find user by username.
        
        Args:
            username: Username to search for (case-insensitive)
            
        Returns:
            User or None if not found
        """
        return self.first(username=username.lower())
    
    def username_exists(self, username: str) -> bool:
        """
        Check if username is already taken.
        
        Args:
            username: Username to check
            
        Returns:
            True if username exists, False otherwise
        """
        return self.find_by_username(username) is not None
    
    def create_user(self, username: str, password: str,
                    email: str = None, role: str = 'teacher') -> User:
        """
        Create new user with hashed password.

        Args:
            username: Username (will be normalized to lowercase)
            password: Plain text password (will be hashed)
            email:    Optional email address
            role:     'teacher' or 'student' (default 'teacher' for backwards
                      compatibility when TEACHER_REG_CODE is not configured)

        Returns:
            Created user (not yet committed)
        """
        user = User(username=username.lower(), email=email, role=role)
        user.set_password(password)
        self.session.add(user)
        return user
    
    def update_password(self, user: User, new_password: str) -> User:
        """
        Update user's password.
        
        Args:
            user: User to update
            new_password: New plain text password
            
        Returns:
            Updated user (not yet committed)
        """
        user.set_password(new_password)
        return user
    
    def authenticate(self, username: str, password: str) -> Optional[User]:
        """
        Authenticate user with username and password.
        
        Args:
            username: Username
            password: Plain text password
            
        Returns:
            User if authentication successful, None otherwise
        """
        user = self.find_by_username(username)
        if user and user.check_password(password):
            return user
        return None
    
