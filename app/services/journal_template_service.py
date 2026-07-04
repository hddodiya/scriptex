"""app/services/journal_template_service.py — Journal template management service."""

from __future__ import annotations

from typing import Optional

from app.models.journal_template import JournalTemplate
from app.repositories.journal_template_repository import JournalTemplateRepository
from app.repositories import ProgramRepository
from app.schemas.journal_template import JournalTemplateSchema
from app.core import ResourceNotFoundError, ResourceConflictError


class JournalTemplateService:
    """CRUD service for journal templates. Admin-only operations."""

    def __init__(
        self,
        repo: Optional[JournalTemplateRepository] = None,
        program_repo: Optional[ProgramRepository] = None,
    ):
        self.repo = repo or JournalTemplateRepository()
        self.program_repo = program_repo or ProgramRepository()

    def list_templates(self) -> list[JournalTemplate]:
        return self.repo.list_all_ordered()

    def get_template(self, template_id: int) -> JournalTemplate:
        t = self.repo.get(template_id)
        if not t:
            raise ResourceNotFoundError('JournalTemplate', template_id)
        return t

    def find_by_program(self, program_id: int) -> Optional[JournalTemplate]:
        """Return template for a program, or None if none assigned."""
        return self.repo.find_by_program(program_id)

    def create_template(self, data: JournalTemplateSchema) -> JournalTemplate:
        if data.program_id:
            existing = self.repo.find_by_program(data.program_id)
            if existing:
                raise ResourceConflictError(
                    'A template for this program already exists. Edit or delete it first.'
                )
        t = self.repo.create(data.model_dump())
        self.repo.commit()
        return t

    def update_template(
        self, template: JournalTemplate, data: JournalTemplateSchema
    ) -> JournalTemplate:
        if data.program_id and data.program_id != template.program_id:
            existing = self.repo.find_by_program(data.program_id)
            if existing and existing.id != template.id:
                raise ResourceConflictError(
                    'A template for this program already exists.'
                )
        for field, value in data.model_dump().items():
            setattr(template, field, value)
        self.repo.commit()
        return template

    def delete_template(self, template: JournalTemplate) -> None:
        self.repo.delete(template)
        self.repo.commit()

    def list_programs(self):
        return self.program_repo.list_all_ordered()
