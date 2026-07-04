"""
app/extensions.py — Flask extension singletons.

Instantiated here without an app object; bound to the app inside
create_app() via the init_app() pattern.

Import from here anywhere in the package to avoid circular imports.
"""

from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect

# Initialize extensions (no app binding yet)
db = SQLAlchemy()
login_manager = LoginManager()
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
)
csrf = CSRFProtect()
