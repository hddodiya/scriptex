"""app/services/academic_service.py — Academic structure service.

Framework-free business logic for Program, Semester, and Subject operations.
"""

from __future__ import annotations

from typing import Optional

from app.models import Program, Semester, Subject
from app.repositories import (
    ProgramRepository,
    SemesterRepository,
    SubjectRepository,
)


class AcademicService:
    """
    Academic structure service.
    
    Handles Program, Semester, and Subject operations.
    Framework-independent - no Flask imports.
    """
    
    def __init__(
        self,
        program_repo: Optional[ProgramRepository] = None,
        semester_repo: Optional[SemesterRepository] = None,
        subject_repo: Optional[SubjectRepository] = None,
    ):
        """
        Initialize academic service.
        
        Args:
            program_repo: Program repository
            semester_repo: Semester repository
            subject_repo: Subject repository
        """
        self.program_repo = program_repo or ProgramRepository()
        self.semester_repo = semester_repo or SemesterRepository()
        self.subject_repo = subject_repo or SubjectRepository()
    
    # ── Program Operations ────────────────────────────────────────────────
    
    def get_or_create_program(self, name: str) -> tuple[Program, bool]:
        """
        Get existing program or create new one.
        
        Args:
            name: Program name
            
        Returns:
            Tuple of (program, created) where created is True if new
        """
        program, created = self.program_repo.get_or_create(name)
        if created:
            self.program_repo.commit()
        
        return program, created
    
    def list_programs(self) -> list[Program]:
        """
        List all programs, ordered by name.
        
        Returns:
            List of programs
        """
        return self.program_repo.list_all_ordered()
    
    # ── Semester Operations ───────────────────────────────────────────────

    def get_or_create_semester(
        self,
        program_id: int,
        number: int,
    ) -> tuple[Semester, bool]:
        """
        Get existing semester or create new one.
        
        Args:
            program_id: Program ID
            number: Semester number
            
        Returns:
            Tuple of (semester, created) where created is True if new
        """
        semester, created = self.semester_repo.get_or_create(
            program_id,
            number
        )
        if created:
            self.semester_repo.commit()
        
        return semester, created
    
    def list_semesters(self, program_id: int) -> list[Semester]:
        """
        List all semesters for a program, ordered by number.
        
        Args:
            program_id: Program ID
            
        Returns:
            List of semesters
        """
        return self.semester_repo.list_by_program(program_id)
    
    # ── Subject Operations ────────────────────────────────────────────────
    
    def get_or_create_subject(
        self,
        semester_id: int,
        name: str,
        code: Optional[str] = None,
    ) -> tuple[Subject, bool]:
        """
        Get existing subject or create new one.
        
        Args:
            semester_id: Semester ID
            name: Subject name
            code: Optional subject code
            
        Returns:
            Tuple of (subject, created) where created is True if new
        """
        subject, created = self.subject_repo.get_or_create(
            semester_id,
            name,
            code
        )
        if created:
            self.subject_repo.commit()
        
        return subject, created
    
    def list_subjects(self, semester_id: int) -> list[Subject]:
        """
        List all subjects for a semester, ordered by name.
        
        Args:
            semester_id: Semester ID
            
        Returns:
            List of subjects
        """
        return self.subject_repo.list_by_semester(semester_id)