"""
app/repositories/journal_repository.py — Journal data access.

Repository for Journal and JournalCollaborator operations.
"""

from typing import Optional, Tuple
from sqlalchemy import or_, func
from sqlalchemy.orm import Session, joinedload
from app.models import Journal, JournalCollaborator, Subject
from app.repositories.base import BaseRepository, delete_entity_images


class JournalRepository(BaseRepository[Journal]):
    """Repository for Journal operations."""
    
    def __init__(self, session: Session = None):
        super().__init__(Journal, session)
    
    def find_by_user(self, user_id: int) -> list[Journal]:
        """
        Find all journals owned by user.
        
        Args:
            user_id: User ID
            
        Returns:
            List of journals ordered by most recent first
        """
        return (
            self.session.query(Journal)
            .filter_by(user_id=user_id)
            .join(Subject)
            .options(joinedload(Journal.subject))
            .order_by(Journal.id.desc())
            .all()
        )
    
    def find_accessible_by_user(self, user_id: int) -> list[Journal]:
        """
        Find all journals accessible by user (owned or collaborated).
        
        Args:
            user_id: User ID
            
        Returns:
            List of accessible journals
        """
        return (
            self.session.query(Journal)
            .outerjoin(JournalCollaborator)
            .filter(
                or_(
                    Journal.user_id == user_id,
                    JournalCollaborator.user_id == user_id
                )
            )
            .options(joinedload(Journal.subject))
            .distinct()
            .order_by(Journal.id.desc())
            .all()
        )

    def find_accessible_by_user_paginated(
        self, user_id: int, page: int = 1, per_page: int = 20
    ) -> Tuple[list[Journal], int]:
        """
        Find paginated journals accessible by user (owned or collaborated).

        Args:
            user_id:  User ID
            page:     1-indexed page number
            per_page: Records per page

        Returns:
            Tuple of (items, total) where total is the full count across all pages
        """
        base_filter = or_(
            Journal.user_id == user_id,
            JournalCollaborator.user_id == user_id,
        )

        total: int = (
            self.session.query(func.count(Journal.id.distinct()))
            .outerjoin(JournalCollaborator)
            .filter(base_filter)
            .scalar()
        ) or 0

        items = (
            self.session.query(Journal)
            .outerjoin(JournalCollaborator)
            .filter(base_filter)
            .options(joinedload(Journal.subject))
            .distinct()
            .order_by(Journal.id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        return items, total
    
    def is_owner(self, journal_id: int, user_id: int) -> bool:
        """
        Check if user owns the journal.
        
        Args:
            journal_id: Journal ID
            user_id: User ID
            
        Returns:
            True if user is owner, False otherwise
        """
        journal = self.get(journal_id)
        return journal is not None and journal.user_id == user_id
    
    def is_accessible(self, journal_id: int, user_id: int) -> bool:
        """
        Check if user can access journal (owner or collaborator).
        
        Args:
            journal_id: Journal ID
            user_id: User ID
            
        Returns:
            True if user has access, False otherwise
        """
        journal = self.get(journal_id)
        if not journal:
            return False
        
        if journal.user_id == user_id:
            return True
        
        collab = (
            self.session.query(JournalCollaborator)
            .filter_by(journal_id=journal_id, user_id=user_id)
            .first()
        )
        return collab is not None
    
    def find_by_user_title_subject(
        self,
        user_id: int,
        title: str,
        subject_id: int,
    ) -> Optional[Journal]:
        """
        Find a journal owned by *user_id* with the given *title* and *subject_id*.

        Used to enforce uniqueness before insertion so we can raise a friendly
        error rather than rely solely on the database constraint.

        Args:
            user_id: Owner's user ID
            title: Journal title (case-sensitive)
            subject_id: Subject ID

        Returns:
            Existing Journal or None
        """
        return (
            self.session.query(Journal)
            .filter_by(user_id=user_id, title=title, subject_id=subject_id)
            .first()
        )

    def delete_with_images(self, journal: Journal, storage_handler: object) -> None:
        """Delete journal and all associated images.

        Args:
            journal: Journal to delete.
            storage_handler: Storage handler with ``delete()`` method.
        """
        if journal.logo_image:
            storage_handler.delete(journal.logo_image)

        for exp in journal.experiments:
            delete_entity_images(exp, storage_handler)

        self.delete(journal)


class JournalCollaboratorRepository(BaseRepository[JournalCollaborator]):
    """Repository for JournalCollaborator operations."""
    
    def __init__(self, session: Session = None):
        super().__init__(JournalCollaborator, session)
    
    def find_by_journal_and_user(
        self, 
        journal_id: int, 
        user_id: int
    ) -> Optional[JournalCollaborator]:
        """
        Find collaboration by journal and user.
        
        Args:
            journal_id: Journal ID
            user_id: User ID
            
        Returns:
            JournalCollaborator or None
        """
        return self.first(journal_id=journal_id, user_id=user_id)
    
    def is_collaborator(self, journal_id: int, user_id: int) -> bool:
        """
        Check if user is a collaborator on journal.
        
        Args:
            journal_id: Journal ID
            user_id: User ID
            
        Returns:
            True if user is collaborator, False otherwise
        """
        return self.find_by_journal_and_user(journal_id, user_id) is not None
    
    def list_by_journal(self, journal_id: int) -> list[JournalCollaborator]:
        """
        List all collaborators for a journal.
        
        Args:
            journal_id: Journal ID
            
        Returns:
            List of collaborators
        """
        return (
            self.session.query(JournalCollaborator)
            .filter_by(journal_id=journal_id)
            .order_by(JournalCollaborator.added_at)
            .all()
        )
    
    def add_collaborator(
        self, 
        journal_id: int, 
        user_id: int
    ) -> JournalCollaborator:
        """
        Add collaborator to journal.
        
        Args:
            journal_id: Journal ID
            user_id: User ID to add
            
        Returns:
            Created collaboration (not yet committed)
            
        Raises:
            ResourceConflictError: If collaboration already exists
        """
        # Check if already exists
        if self.is_collaborator(journal_id, user_id):
            from app.core import ResourceConflictError
            raise ResourceConflictError(
                'User is already a collaborator on this journal'
            )
        
        collab = self.create({
            'journal_id': journal_id,
            'user_id': user_id,
        })
        return collab
    
    def remove_collaborator(
        self, 
        journal_id: int, 
        user_id: int
    ) -> bool:
        """
        Remove collaborator from journal.
        
        Args:
            journal_id: Journal ID
            user_id: User ID to remove
            
        Returns:
            True if removed, False if not found
        """
        collab = self.find_by_journal_and_user(journal_id, user_id)
        if collab:
            self.delete(collab)
            return True
        return False
