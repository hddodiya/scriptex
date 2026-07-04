"""
config/testing.py — Testing configuration.

In-memory database and disabled security features for fast tests.
"""

from .base import BaseConfig


class TestingConfig(BaseConfig):
    """Testing environment configuration."""
    
    DEBUG = False
    TESTING = True
    
    # In-memory SQLite for tests
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_ECHO = False
    
    # Disable CSRF for easier testing
    WTF_CSRF_ENABLED = False
    
    # Relax security for tests
    REMEMBER_COOKIE_SECURE = False
    SESSION_COOKIE_SECURE = False
    
    # Fast password hashing for tests
    # (Would use werkzeug's plain hash if available, but we'll keep default)
    
    # Minimal logging during tests
    LOG_LEVEL = 'ERROR'
