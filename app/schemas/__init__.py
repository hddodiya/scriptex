"""
app/schemas — Pydantic validation schemas package.

All input validation and response serialization schemas.
"""

from .auth import LoginSchema, RegisterSchema
from .academic import (
    ProgramSchema,
    SemesterSchema,
    SubjectSchema,
)
from .journal import (
    CreateJournalSchema,
    AddCollaboratorSchema,
    ReorderExperimentsSchema,
)
from .experiment import (
    ExperimentSchema,
    ExperimentUpdateSchema,
    BulkExperimentSchema,
)
from .journal_template import JournalTemplateSchema

__all__ = [
    # Auth
    'LoginSchema',
    'RegisterSchema',
    # Academic
    'ProgramSchema',
    'SemesterSchema',
    'SubjectSchema',
    # Journal
    'CreateJournalSchema',
    'AddCollaboratorSchema',
    'ReorderExperimentsSchema',
    # Experiment
    'ExperimentSchema',
    'ExperimentUpdateSchema',
    'BulkExperimentSchema',
    # Template
    'JournalTemplateSchema',
]