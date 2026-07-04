"""
app/repositories — Data access layer.

Repository pattern for database operations abstraction.
All database queries should go through repositories.
"""

from .base import BaseRepository
from .user_repository import UserRepository
from .academic_repository import (
    ProgramRepository,
    SemesterRepository,
    SubjectRepository,
)
from .journal_repository import (
    JournalRepository,
    JournalCollaboratorRepository,
)
from .experiment_repository import ExperimentRepository
from .journal_template_repository import JournalTemplateRepository

__all__ = [
    'BaseRepository',
    'UserRepository',
    'ProgramRepository',
    'SemesterRepository',
    'SubjectRepository',
    'JournalRepository',
    'JournalCollaboratorRepository',
    'ExperimentRepository',
    'JournalTemplateRepository',
]