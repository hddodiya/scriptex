"""app/routes - Flask blueprints package.

Central imports for all blueprints and shared route-level helpers.
"""

# _helpers is a standalone module (no blueprint deps) so blueprints can import
# _safe_referrer / _build_storage from it without causing a circular import.
from app.routes._helpers import _safe_referrer, _build_storage  # noqa: F401

from app.routes.auth import auth_bp
from app.routes.journal import journals_bp
from app.routes.experiment import experiments_bp
from app.routes.pdf import pdf_bp
from app.routes.api import api_bp
from app.routes.csv_io import csv_bp
from app.routes.admin import admin_bp

__all__ = [
    "auth_bp", "journals_bp", "experiments_bp", "pdf_bp",
    "api_bp", "csv_bp", "admin_bp",
    "_safe_referrer", "_build_storage",
]
