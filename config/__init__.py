"""
config — Configuration module.

Provides environment-specific configuration classes.

Usage:
    from config import get_config
    
    config = get_config('development')
    app.config.from_object(config)
"""

import os
from .base import BaseConfig
from .development import DevelopmentConfig
from .production import ProductionConfig
from .testing import TestingConfig


# Configuration map
config_map = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
}


def get_config(env_name: str = None):
    """
    Get configuration class for the specified environment.
    
    Args:
        env_name: Environment name ('development', 'production', 'testing')
                  If None, reads from APP_ENV or FLASK_ENV environment variable
    
    Returns:
        Configuration class
    """
    if env_name is None:
        env_name = os.environ.get('APP_ENV') or os.environ.get('FLASK_ENV') or 'default'
    
    return config_map.get(env_name, config_map['default'])


__all__ = [
    'BaseConfig',
    'DevelopmentConfig',
    'ProductionConfig',
    'TestingConfig',
    'get_config',
    'config_map',
]
