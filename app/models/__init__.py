"""
app/models — Database models package.

All SQLAlchemy models for the application.
"""

from app.extensions import db, login_manager

# Import all models
from .user import User
from .academic import Program, Semester, Subject
from .journal import Journal, Experiment, JournalCollaborator
from .journal_template import JournalTemplate


# ── Flask-Login user loader ──────────────────────────────────────────────
@login_manager.user_loader
def load_user(user_id: str):
    """Load user by ID for Flask-Login."""
    return db.session.get(User, int(user_id))
