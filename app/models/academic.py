"""
app/models/academic.py — Academic structure models.

Program → Semester → Subject hierarchy.
"""

from app.extensions import db


class Program(db.Model):
    """
    A degree programme (e.g. "B.Pharm", "M.Pharm").
    
    Programs contain multiple semesters.
    """
    
    __tablename__ = 'program'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, unique=True, index=True)
    
    # Relationships
    semesters = db.relationship(
        'Semester',
        backref='program',
        cascade='all, delete-orphan',
        lazy=True,
        order_by='Semester.number',
    )
    template = db.relationship(
        'JournalTemplate',
        backref='program',
        foreign_keys='JournalTemplate.program_id',
        uselist=False,
        lazy=True,
    )
    
    def __repr__(self):
        return f'<Program {self.name}>'


class Semester(db.Model):
    """
    A numbered semester belonging to a Programme.
    
    Each semester contains multiple subjects.
    """
    
    __tablename__ = 'semester'
    
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.Integer, nullable=False)
    program_id = db.Column(
        db.Integer,
        db.ForeignKey('program.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    
    # Unique constraint: one semester number per program
    __table_args__ = (
        db.UniqueConstraint('program_id', 'number', name='uq_program_semester'),
    )
    
    # Relationships
    subjects = db.relationship(
        'Subject',
        backref='semester',
        cascade='all, delete-orphan',
        lazy=True,
        order_by='Subject.name',
    )
    
    def __repr__(self):
        return f'<Semester {self.number} of Program {self.program_id}>'


class Subject(db.Model):
    """
    A subject / paper within a Semester.
    
    Subjects contain journals (practical/lab records).
    """
    
    __tablename__ = 'subject'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(50), nullable=True)
    semester_id = db.Column(
        db.Integer,
        db.ForeignKey('semester.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    
    # Unique constraint: one subject name per semester
    __table_args__ = (
        db.UniqueConstraint('semester_id', 'name', name='uq_semester_subject'),
    )
    
    # Relationships
    journals = db.relationship(
        'Journal',
        backref='subject',
        cascade='all, delete-orphan',
        lazy=True,
    )
    
    def __repr__(self):
        code_str = f' ({self.code})' if self.code else ''
        return f'<Subject {self.name}{code_str}>'
