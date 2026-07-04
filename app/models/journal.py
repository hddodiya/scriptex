"""
app/models/journal.py — Journal and experiment models.

Journal contains experiments, supports collaboration.
"""

from app.extensions import db


class Journal(db.Model):
    """
    A lab journal belonging to a User and Subject.
    
    Contains multiple experiments and can have collaborators.
    """
    
    __tablename__ = 'journal'
    
    # A user cannot have two journals with the same title under the same subject.
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'title', 'subject_id',
            name='uq_journal_user_title_subject',
        ),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey('subject.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    # M-07: Changed to nullable=False to enforce that every journal must have an
    # owner. Existing rows without an owner would fail this constraint; a startup
    # migration should be used to clean orphaned rows before enabling this.
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    
    # College logo stored as uploaded filename
    # Rendered as watermark at ~8% opacity centered on every PDF page
    logo_image = db.Column(db.String(300), nullable=True)

    # Optional link to the program's journal template (set on creation)
    template_id = db.Column(
        db.Integer,
        db.ForeignKey('journal_template.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )
    
    # m-01: Use server_default so the DB evaluates now() at INSERT time,
    # not at Python class-definition time (which gives every row the same stamp).
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, server_default=db.func.now(), onupdate=db.func.now())
    
    # Relationships
    experiments = db.relationship(
        'Experiment',
        backref='journal',
        cascade='all, delete-orphan',
        order_by='Experiment.order_index',
        lazy=True,
    )
    
    collaborators = db.relationship(
        'JournalCollaborator',
        backref='journal',
        cascade='all, delete-orphan',
        lazy=True,
    )
    
    def __repr__(self):
        return f'<Journal {self.title}>'


class Experiment(db.Model):
    """
    A single experiment entry inside a Journal.
    
    Contains all experimental data: aim, procedure, observations, results, etc.
    """
    
    __tablename__ = 'experiment'
    
    id = db.Column(db.Integer, primary_key=True)
    journal_id = db.Column(
        db.Integer,
        db.ForeignKey('journal.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    order_index = db.Column(db.Integer, nullable=False, default=0)
    
    # ── Basic info ────────────────────────────────────────────────────────
    experiment_number = db.Column(db.String(50), nullable=True)
    experiment_title = db.Column(db.String(300), nullable=True)
    date = db.Column(db.String(100), nullable=True)
    
    # ── Content fields (plain text) ───────────────────────────────────────
    aim = db.Column(db.Text, nullable=True)
    calculation = db.Column(db.Text, nullable=True)
    
    # ── Content fields (HTML from Quill editor) ──────────────────────────
    requirements = db.Column(db.Text, nullable=True)
    theory = db.Column(db.Text, nullable=True)
    procedure = db.Column(db.Text, nullable=True)
    observation_text = db.Column(db.Text, nullable=True)
    reaction = db.Column(db.Text, nullable=True)
    result = db.Column(db.Text, nullable=True)
    conclusion = db.Column(db.Text, nullable=True)
    
    # ── Toggles (include sections in PDF) ────────────────────────────────
    include_theory = db.Column(db.Boolean, default=True)
    include_observation = db.Column(db.Boolean, default=True)
    include_calculation = db.Column(db.Boolean, default=True)
    include_conclusion = db.Column(db.Boolean, default=True)
    include_study_questions = db.Column(db.Boolean, default=True)
    include_references = db.Column(db.Boolean, default=False)
    include_reaction = db.Column(db.Boolean, default=False)
    include_requirements = db.Column(db.Boolean, default=True)
    include_procedure = db.Column(db.Boolean, default=True)
    include_data_tables = db.Column(db.Boolean, default=True)
    include_graph = db.Column(db.Boolean, default=True)
    include_result = db.Column(db.Boolean, default=True)
    
    # ── Formulation section ────────────────────────────────────────────────
    formulation = db.Column(db.Text, nullable=True)
    formulation_tables_json = db.Column(db.Text, nullable=True)
    include_formulation = db.Column(db.Boolean, default=True)
    latex_formulation = db.Column(db.Boolean, default=False)

    # ── LaTeX mode toggles (raw LaTeX vs HTML) ────────────────────────────
    latex_theory = db.Column(db.Boolean, default=False)
    latex_observation = db.Column(db.Boolean, default=False)
    latex_calculation = db.Column(db.Boolean, default=False)
    latex_result = db.Column(db.Boolean, default=False)
    latex_tables = db.Column(db.Boolean, default=False)
    latex_requirements = db.Column(db.Boolean, default=False)
    latex_reaction = db.Column(db.Boolean, default=False)
    latex_procedure = db.Column(db.Boolean, default=False)
    
    # ── Images ────────────────────────────────────────────────────────────
    theory_image = db.Column(db.String(300), nullable=True)
    theory_image_caption = db.Column(db.String(300), nullable=True)
    
    graph_image = db.Column(db.String(300), nullable=True)
    graph_image_caption = db.Column(db.String(300), nullable=True)
    
    observation_image = db.Column(db.String(300), nullable=True)
    observation_image_caption = db.Column(db.String(300), nullable=True)
    
    observation_image_2 = db.Column(db.String(300), nullable=True)
    observation_image_2_caption = db.Column(db.String(300), nullable=True)
    
    # ── JSON fields (stored as text, parsed at runtime) ───────────────────
    tables_json = db.Column(db.Text, nullable=True)  # Table data
    procedure_json = db.Column(db.Text, nullable=True)  # Procedure steps
    observation_json = db.Column(db.Text, nullable=True)  # Observation data
    study_questions_json = db.Column(db.Text, nullable=True)  # Study questions
    
    # ── Line counts (for blank space in PDF) ──────────────────────────────
    result_lines = db.Column(db.Integer, default=4)
    conclusion_lines = db.Column(db.Integer, default=3)
    reference_lines = db.Column(db.Integer, default=4)
    calc_extra_pages = db.Column(db.Integer, default=0)
    
    # ── Timestamps ────────────────────────────────────────────────────────
    # m-01: server_default ensures the DB clock is used at INSERT time.
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, server_default=db.func.now(), onupdate=db.func.now())
    
    def __repr__(self):
        title = self.experiment_title or f'Exp {self.order_index}'
        return f'<Experiment {title}>'


class JournalCollaborator(db.Model):
    """
    M2M relationship: Users who can access a Journal (beyond the owner).
    
    Collaborators can view and edit experiments but cannot delete
    the journal or change its settings.
    """
    
    __tablename__ = 'journal_collaborator'
    
    id = db.Column(db.Integer, primary_key=True)
    journal_id = db.Column(
        db.Integer,
        db.ForeignKey('journal.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    added_at = db.Column(db.DateTime, server_default=db.func.now())

    # Relationship to User so templates can access c.user.username
    user = db.relationship('User', foreign_keys=[user_id], lazy='joined')

    # Unique constraint: one user can only collaborate once per journal
    __table_args__ = (
        db.UniqueConstraint('journal_id', 'user_id', name='uq_journal_user_collab'),
    )
    
    def __repr__(self):
        return f'<JournalCollaborator journal={self.journal_id} user={self.user_id}>'
