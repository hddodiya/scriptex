"""
app/repositories/academic_repository.py — Academic structure data access.

Repositories for Program, Semester, and Subject models.
"""

from typing import Optional
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import Program, Semester, Subject
from app.repositories.base import BaseRepository


class ProgramRepository(BaseRepository[Program]):
    """Repository for Program operations."""
    
    def __init__(self, session: Session = None):
        super().__init__(Program, session)
    
    def find_by_name(self, name: str) -> Optional[Program]:
        """
        Find program by name.
        
        Args:
            name: Program name
            
        Returns:
            Program or None if not found
        """
        return self.first(name=name)
    
    def get_or_create(self, name: str) -> tuple[Program, bool]:
        """
        Get existing program or create new one.

        Race-condition safe: if a concurrent transaction inserts the
        same row between our SELECT and INSERT, the IntegrityError is
        caught, the session is rolled back, and the existing row is
        returned.

        Args:
            name: Program name
            
        Returns:
            Tuple of (program, created) where created is True if new
        """
        program = self.find_by_name(name)
        if program:
            return program, False

        try:
            program = self.create({'name': name})
            self.flush()
            return program, True
        except IntegrityError:
            self.rollback()
            program = self.find_by_name(name)
            if program:
                return program, False
            raise  # pragma: no cover — unexpected constraint violation
    
    def list_all_ordered(self) -> list[Program]:
        """
        Get all programs ordered by name.
        
        Returns:
            List of programs
        """
        return (
            self.session.query(Program)
            .order_by(Program.name)
            .all()
        )


class SemesterRepository(BaseRepository[Semester]):
    """Repository for Semester operations."""
    
    def __init__(self, session: Session = None):
        super().__init__(Semester, session)
    
    def find_by_program_and_number(
        self, 
        program_id: int, 
        number: int
    ) -> Optional[Semester]:
        """
        Find semester by program ID and number.
        
        Args:
            program_id: Program ID
            number: Semester number
            
        Returns:
            Semester or None if not found
        """
        return (
            self.session.query(Semester)
            .filter_by(program_id=program_id, number=number)
            .first()
        )
    
    def get_or_create(
        self, 
        program_id: int, 
        number: int
    ) -> tuple[Semester, bool]:
        """
        Get existing semester or create new one.

        Race-condition safe: catches IntegrityError from a concurrent
        duplicate insert and retries the lookup.

        Args:
            program_id: Program ID
            number: Semester number
            
        Returns:
            Tuple of (semester, created) where created is True if new
        """
        semester = self.find_by_program_and_number(program_id, number)
        if semester:
            return semester, False

        try:
            semester = self.create({'program_id': program_id, 'number': number})
            self.flush()
            return semester, True
        except IntegrityError:
            self.rollback()
            semester = self.find_by_program_and_number(program_id, number)
            if semester:
                return semester, False
            raise  # pragma: no cover
    
    def list_by_program(self, program_id: int) -> list[Semester]:
        """
        List all semesters for a program, ordered by number.
        
        Args:
            program_id: Program ID
            
        Returns:
            List of semesters
        """
        return (
            self.session.query(Semester)
            .filter_by(program_id=program_id)
            .order_by(Semester.number)
            .all()
        )


class SubjectRepository(BaseRepository[Subject]):
    """Repository for Subject operations."""
    
    def __init__(self, session: Session = None):
        super().__init__(Subject, session)
    
    def find_by_semester_and_name(
        self, 
        semester_id: int, 
        name: str
    ) -> Optional[Subject]:
        """
        Find subject by semester ID and name.
        
        Args:
            semester_id: Semester ID
            name: Subject name
            
        Returns:
            Subject or None if not found
        """
        return (
            self.session.query(Subject)
            .filter_by(semester_id=semester_id, name=name)
            .first()
        )
    
    def get_or_create(
        self, 
        semester_id: int, 
        name: str, 
        code: Optional[str] = None
    ) -> tuple[Subject, bool]:
        """
        Get existing subject or create new one.

        Race-condition safe: catches IntegrityError from a concurrent
        duplicate insert and retries the lookup.

        Args:
            semester_id: Semester ID
            name: Subject name
            code: Optional subject code
            
        Returns:
            Tuple of (subject, created) where created is True if new
        """
        subject = self.find_by_semester_and_name(semester_id, name)
        if subject:
            return subject, False

        try:
            subject = self.create({
                'semester_id': semester_id,
                'name': name,
                'code': code,
            })
            self.flush()
            return subject, True
        except IntegrityError:
            self.rollback()
            subject = self.find_by_semester_and_name(semester_id, name)
            if subject:
                return subject, False
            raise  # pragma: no cover
    
    def list_by_semester(self, semester_id: int) -> list[Subject]:
        """
        List all subjects for a semester, ordered by name.
        
        Args:
            semester_id: Semester ID
            
        Returns:
            List of subjects
        """
        return (
            self.session.query(Subject)
            .filter_by(semester_id=semester_id)
            .order_by(Subject.name)
            .all()
        )
    

