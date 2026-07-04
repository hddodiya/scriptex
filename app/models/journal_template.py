"""app/models/journal_template.py — Journal template model.

Defines per-program default section settings for experiments.
Only admins can create and manage templates.
"""

from app.extensions import db


class JournalTemplate(db.Model):
    """
    A reusable template that sets default section toggles for experiments
    created in journals belonging to a given program.

    When a teacher creates an experiment inside a journal whose program
    has a template, the form pre-selects sections according to the template.
    """

    __tablename__ = 'journal_template'

    id   = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)

    # One template per program (null = generic / no specific program)
    program_id = db.Column(
        db.Integer,
        db.ForeignKey('program.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
        unique=True,   # one template per program
    )

    # ── Default section toggles ────────────────────────────────────────
    include_theory          = db.Column(db.Boolean, default=True)
    include_observation     = db.Column(db.Boolean, default=True)
    include_calculation     = db.Column(db.Boolean, default=True)
    include_conclusion      = db.Column(db.Boolean, default=True)
    include_study_questions = db.Column(db.Boolean, default=True)
    include_references      = db.Column(db.Boolean, default=False)
    include_reaction        = db.Column(db.Boolean, default=False)
    include_requirements    = db.Column(db.Boolean, default=True)
    include_formulation     = db.Column(db.Boolean, default=True)
    include_procedure       = db.Column(db.Boolean, default=True)
    include_data_tables     = db.Column(db.Boolean, default=True)
    include_graph           = db.Column(db.Boolean, default=True)
    include_result          = db.Column(db.Boolean, default=True)

    # ── Default line / page counts ─────────────────────────────────────
    result_lines      = db.Column(db.Integer, default=4)
    conclusion_lines  = db.Column(db.Integer, default=3)
    reference_lines   = db.Column(db.Integer, default=4)
    calc_extra_pages  = db.Column(db.Integer, default=0)

    created_at = db.Column(db.DateTime, default=db.func.now())
    updated_at = db.Column(
        db.DateTime, default=db.func.now(), onupdate=db.func.now()
    )

    def __repr__(self) -> str:
        return f'<JournalTemplate {self.name}>'
