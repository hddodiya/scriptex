"""
config/production.py — Production configuration.

Security-hardened settings for production deployment.
"""

from .base import BaseConfig


class ProductionConfig(BaseConfig):
    """Production environment configuration."""
    
    DEBUG = False
    TESTING = False
    
    # No SQL echo in production (performance)
    SQLALCHEMY_ECHO = False
    
    # Strict security settings
    REMEMBER_COOKIE_SECURE = True
    SESSION_COOKIE_SECURE = True
    
    # Production logging
    LOG_LEVEL = 'WARNING'
    
    # CSRF protection always on
    WTF_CSRF_ENABLED = True
    
    # Use PostgreSQL in production (override via DATABASE_URL env var)
    # SQLALCHEMY_DATABASE_URI will come from environment variable
