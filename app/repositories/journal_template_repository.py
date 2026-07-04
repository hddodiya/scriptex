"""
app/repositories/journal_template_repository.py — Journal template data access.
"""

from typing import Optional
from sqlalchemy.orm import Session

from app.models.journal_template import JournalTemplate
from app.repositories.base import BaseRepository


class JournalTemplateRepository(BaseRepository[JournalTemplate]):
    """Repository for JournalTemplate operations."""

    def __init__(self, session: Session = None):
        super().__init__(JournalTemplate, session)

    def find_by_program(self, program_id: int) -> Optional[JournalTemplate]:
        """Return the template assigned to a program, or None."""
        return self.first(program_id=program_id)

    def list_all_ordered(self) -> list[JournalTemplate]:
        """Return all templates ordered by name."""
        return (
            self.session.query(JournalTemplate)
            .order_by(JournalTemplate.name)
            .all()
        )
