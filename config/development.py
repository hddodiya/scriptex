"""
config/development.py — Development configuration.

Enables debug mode, verbose logging, and development-friendly settings.
"""

from .base import BaseConfig


class DevelopmentConfig(BaseConfig):
    """Development environment configuration."""
    
    DEBUG = True
    TESTING = False
    
    # More verbose database logging in development
    SQLALCHEMY_ECHO = True
    
    # Relaxed security for local development
    REMEMBER_COOKIE_SECURE = False
    SESSION_COOKIE_SECURE = False
    
    # Verbose logging
    LOG_LEVEL = 'DEBUG'
    
    # Disable CSRF for easier API testing (re-enable in production!)
    WTF_CSRF_ENABLED = True  # Keep enabled even in dev for security practice
