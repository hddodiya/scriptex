"""app/services/journal_service.py — Journal management service.

Framework-free business logic for journal operations.
"""

from __future__ import annotations

import math
from typing import Optional

from app.models import Journal, JournalCollaborator, User
from app.repositories import (
    JournalRepository,
    JournalCollaboratorRepository,
    ProgramRepository,
    SemesterRepository,
    SubjectRepository,
    UserRepository,
)
from app.schemas import (
    CreateJournalSchema,
    AddCollaboratorSchema,
    ReorderExperimentsSchema,
)
from app.core import (
    JournalServiceError,
    ResourceNotFoundError,
    ResourceConflictError,
    AuthorizationError,
)
from app.infrastructure.storage.base import StorageInterface


class JournalService:
    """
    Journal management service.
    
    Handles journal creation, collaboration, and deletion.
    Framework-independent - no Flask imports.
    """
    
    def __init__(
        self,
        journal_repo: Optional[JournalRepository] = None,
        collaborator_repo: Optional[JournalCollaboratorRepository] = None,
        program_repo: Optional[ProgramRepository] = None,
        semester_repo: Optional[SemesterRepository] = None,
        subject_repo: Optional[SubjectRepository] = None,
        user_repo: Optional[UserRepository] = None,
        storage: Optional[StorageInterface] = None,
    ):
        """
        Initialize journal service.
        
        Args:
            journal_repo: Journal repository
            collaborator_repo: Collaborator repository
            program_repo: Program repository
            semester_repo: Semester repository
            subject_repo: Subject repository
            user_repo: User repository
            storage: Storage handler for file operations
        """
        self.journal_repo = journal_repo or JournalRepository()
        self.collaborator_repo = collaborator_repo or JournalCollaboratorRepository()
        self.program_repo = program_repo or ProgramRepository()
        self.semester_repo = semester_repo or SemesterRepository()
        self.subject_repo = subject_repo or SubjectRepository()
        self.user_repo = user_repo or UserRepository()
        self.storage = storage
    
    def create_journal(
        self,
        user_id: int,
        data: CreateJournalSchema,
        logo_file=None,
    ) -> Journal:
        """
        Create a new journal.
        
        Handles cascading creation of Program → Semester → Subject
        if they don't exist.
        
        Args:
            user_id: Owner's user ID
            data: Validated journal data
            logo_file: Optional logo file (file-like object)
            
        Returns:
            Created journal
            
        Raises:
            JournalServiceError: If creation fails
            ResourceNotFoundError: If subject_id provided but not found
        """
        # Resolve or create the academic hierarchy
        subject_id = self._resolve_subject(data)

        # Guard: reject duplicate title for same user + subject
        existing = self.journal_repo.find_by_user_title_subject(
            user_id, data.title, subject_id
        )
        if existing:
            raise ResourceConflictError(
                f"You already have a journal named \"{data.title}\" "
                "for this subject."
            )

        # Look up template for the program (if any)
        from app.repositories.journal_template_repository import JournalTemplateRepository
        from app.models import Subject
        subject = self.subject_repo.get(subject_id)
        template_id = None
        if subject:
            semester = subject.semester
            if semester:
                tmpl = JournalTemplateRepository().find_by_program(semester.program_id)
                if tmpl:
                    template_id = tmpl.id

        # Create journal
        journal = self.journal_repo.create({
            'title': data.title,
            'subject_id': subject_id,
            'user_id': user_id,
            'template_id': template_id,
        })
        self.journal_repo.flush()  # Get journal.id

        # Handle logo upload
        if logo_file and self.storage:
            logo_filename = self.storage.save(logo_file, f'logo_{journal.id}')
            journal.logo_image = logo_filename
        
        self.journal_repo.commit()
        
        return journal
    
    def _resolve_subject(self, data: CreateJournalSchema) -> int:
        """
        Resolve subject ID from data.
        
        If subject_id is provided, use it.
        Otherwise, cascade create Program → Semester → Subject.
        
        Args:
            data: Journal creation data
            
        Returns:
            Subject ID
            
        Raises:
            JournalServiceError: If resolution fails
        """
        # If subject_id is directly provided, use it
        if data.subject_id:
            subject = self.subject_repo.get(data.subject_id)
            if not subject:
                raise ResourceNotFoundError('Subject', data.subject_id)
            return data.subject_id
        
        # Otherwise, cascade create
        if not data.program_name or not data.semester_number or not data.subject_name:
            raise JournalServiceError(
                'Either subject_id or (program_name, semester_number, subject_name) '
                'must be provided.'
            )
        
        # Get or create program
        program, _ = self.program_repo.get_or_create(data.program_name)

        # Get or create semester
        semester, _ = self.semester_repo.get_or_create(
            program.id,
            data.semester_number
        )

        # Get or create subject
        subject, _ = self.subject_repo.get_or_create(
            semester.id,
            data.subject_name,
            data.subject_code
        )
        
        return subject.id
    
    def delete_journal(self, journal: Journal) -> None:
        """
        Delete journal and all associated files.
        
        Args:
            journal: Journal to delete
        """
        if self.storage:
            self.journal_repo.delete_with_images(journal, self.storage)
        else:
            self.journal_repo.delete(journal)
        
        self.journal_repo.commit()
    
    def get_accessible_journals(self, user_id: int) -> list[Journal]:
        """
        Get all journals accessible by user (owned + collaborated).

        Args:
            user_id: User ID

        Returns:
            List of accessible journals
        """
        return self.journal_repo.find_accessible_by_user(user_id)

    def get_accessible_journals_paginated(
        self,
        user_id: int,
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """
        Get a paginated list of journals accessible by user.

        Args:
            user_id:  User ID
            page:     1-indexed page number
            per_page: Records per page (caller should cap this)

        Returns:
            Dict with keys: items, total, page, per_page,
                            total_pages, has_next, has_prev
        """
        items, total = self.journal_repo.find_accessible_by_user_paginated(
            user_id, page, per_page
        )
        total_pages = math.ceil(total / per_page) if total > 0 else 1
        return {
            'journals': items,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_prev': page > 1,
        }
    
    def get_journal(self, journal_id: int) -> Journal:
        """
        Get journal by ID.
        
        Args:
            journal_id: Journal ID
            
        Returns:
            Journal
            
        Raises:
            ResourceNotFoundError: If journal not found
        """
        return self.journal_repo.get_or_fail(journal_id)
    
    def can_access(self, journal_id: int, user_id: int) -> bool:
        """
        Check if user can access journal.
        
        Args:
            journal_id: Journal ID
            user_id: User ID
            
        Returns:
            True if user has access
        """
        return self.journal_repo.is_accessible(journal_id, user_id)
    
    def is_owner(self, journal_id: int, user_id: int) -> bool:
        """
        Check if user owns journal.
        
        Args:
            journal_id: Journal ID
            user_id: User ID
            
        Returns:
            True if user is owner
        """
        return self.journal_repo.is_owner(journal_id, user_id)
    
    def add_collaborator(
        self,
        journal: Journal,
        data: AddCollaboratorSchema,
        current_user_id: int,
    ) -> JournalCollaborator:
        """
        Add collaborator to journal.
        
        Args:
            journal: Journal to add collaborator to
            data: Validated collaborator data
            current_user_id: ID of user making the request
            
        Returns:
            Created collaboration
            
        Raises:
            AuthorizationError: If current user is not owner
            ResourceNotFoundError: If username not found
            ResourceConflictError: If user already collaborates
            JournalServiceError: If trying to add owner as collaborator
        """
        # Only owner can add collaborators
        if journal.user_id != current_user_id:
            raise AuthorizationError('Only the journal owner can add collaborators.')
        
        # Find user by email
        user = self.user_repo.find_by_email(data.collaborator_email)
        if not user:
            raise ResourceNotFoundError('User', data.collaborator_email)
        
        # Can't add owner as collaborator
        if user.id == journal.user_id:
            raise JournalServiceError('Cannot add the journal owner as a collaborator.')
        
        # Add collaboration
        collab = self.collaborator_repo.add_collaborator(journal.id, user.id)
        self.collaborator_repo.commit()
        
        return collab
    
    def remove_collaborator(
        self,
        journal: Journal,
        user_id: int,
        current_user_id: int,
    ) -> bool:
        """
        Remove collaborator from journal.
        
        Args:
            journal: Journal to remove collaborator from
            user_id: ID of user to remove
            current_user_id: ID of user making the request
            
        Returns:
            True if removed, False if not found
            
        Raises:
            AuthorizationError: If current user is not owner
        """
        # Only owner can remove collaborators
        if journal.user_id != current_user_id:
            raise AuthorizationError('Only the journal owner can remove collaborators.')
        
        removed = self.collaborator_repo.remove_collaborator(journal.id, user_id)
        if removed:
            self.collaborator_repo.commit()
        
        return removed
    
    def get_collaborators(self, journal_id: int) -> list[JournalCollaborator]:
        """
        Get all collaborators for a journal.
        
        Args:
            journal_id: Journal ID
            
        Returns:
            List of collaborators
        """
        return self.collaborator_repo.list_by_journal(journal_id)