"""
app/models/user.py — User model.

Authentication and user management.
"""

from flask_login import UserMixin
from app.extensions import db
from app.core import hash_password, verify_password


class User(db.Model, UserMixin):
    """
    Application user.
    
    Each user owns their own set of journals and can collaborate
    on journals owned by others.
    """
    
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False, unique=True, index=True)
    email = db.Column(db.String(200), nullable=True, unique=True, index=True)
    password_hash = db.Column(db.String(200), nullable=False)
    # 'teacher' can create journals; 'student' can only collaborate on invited journals.
    # server_default='teacher' keeps all existing DB rows as teachers (backwards-compatible).
    role = db.Column(db.String(20), nullable=False, default='teacher', server_default='teacher')
    # m-01: server_default ensures the DB clock is used at INSERT time,
    # not Python class-load time (which gives every row the same timestamp).
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    @property
    def is_admin(self) -> bool:
        """True for admins only — full control."""
        return self.role == 'admin'

    @property
    def is_teacher(self) -> bool:
        """True for teachers and admins — can create/delete journals and experiments."""
        return self.role in ('teacher', 'admin')

    @property
    def is_student(self) -> bool:
        """True for students — can create/edit experiments and download PDFs."""
        return self.role == 'student'
    
    # Relationships
    journals = db.relationship(
        'Journal',
        backref='owner',
        cascade='all, delete-orphan',
        lazy=True,
    )
    
    collaborations = db.relationship(
        'JournalCollaborator',
        backref='collaborator',
        cascade='all, delete-orphan',
        lazy=True,
    )
    
    def set_password(self, password: str) -> None:
        """Hash and store password."""
        self.password_hash = hash_password(password)
    
    def check_password(self, password: str) -> bool:
        """Verify password against stored hash."""
        return verify_password(password, self.password_hash)
    
    def __repr__(self):
        return f'<User {self.username}>'
