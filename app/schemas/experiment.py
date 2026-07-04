"""
app/schemas/experiment.py — Experiment schemas.

Validation for experiment creation and updates.
Complex schema with many optional fields.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.core.validators import validate_integer_range, validate_json_field


class ExperimentSchema(BaseModel):
    """Experiment creation/update validation."""
    
    # Basic info
    experiment_number: Optional[str] = Field(None, max_length=50)
    experiment_title: Optional[str] = Field(None, max_length=300)
    date: Optional[str] = Field(None, max_length=100)
    
    # Plain text content
    aim: Optional[str] = None
    calculation: Optional[str] = None
    
    # Rich text content (HTML from Quill)
    requirements: Optional[str] = None
    theory: Optional[str] = None
    procedure: Optional[str] = None
    observation_text: Optional[str] = None
    reaction: Optional[str] = None
    result: Optional[str] = None
    conclusion: Optional[str] = None
    
    # Formulation section
    formulation: Optional[str] = None
    include_formulation: bool = True
    latex_formulation: bool = False
    formulation_tables_json: Optional[str] = None

    # Section toggles
    include_theory: bool = True
    include_observation: bool = True
    include_calculation: bool = True
    include_conclusion: bool = True
    include_study_questions: bool = True
    include_references: bool = False
    include_reaction: bool = False
    include_requirements: bool = True
    include_procedure: bool = True
    include_data_tables: bool = True
    include_graph: bool = True
    include_result: bool = True
    
    # LaTeX mode toggles
    latex_theory: bool = False
    latex_observation: bool = False
    latex_calculation: bool = False
    latex_result: bool = False
    latex_tables: bool = False
    latex_requirements: bool = False
    latex_reaction: bool = False
    latex_procedure: bool = False
    
    # Image captions
    theory_image_caption: Optional[str] = Field(None, max_length=300)
    graph_image_caption: Optional[str] = Field(None, max_length=300)
    observation_image_caption: Optional[str] = Field(None, max_length=300)
    observation_image_2_caption: Optional[str] = Field(None, max_length=300)
    
    # JSON fields (validated as JSON strings)
    tables_json: Optional[str] = None
    procedure_json: Optional[str] = None
    observation_json: Optional[str] = None
    study_questions_json: Optional[str] = None
    
    # Line counts
    result_lines: int = Field(4, ge=1, le=30)
    conclusion_lines: int = Field(3, ge=1, le=30)
    reference_lines: int = Field(4, ge=1, le=30)
    calc_extra_pages: int = Field(0, ge=0, le=3)
    
    @field_validator('tables_json', 'procedure_json', 'observation_json', 'study_questions_json', 'formulation_tables_json')
    @classmethod
    def validate_json_fields(cls, v: Optional[str]) -> Optional[str]:
        """Validate JSON fields are valid JSON or empty."""
        if not v:
            return None
        
        is_valid, error = validate_json_field(v)
        if not is_valid:
            raise ValueError(error)
        
        return v
    
    @field_validator('result_lines', 'conclusion_lines', 'reference_lines')
    @classmethod
    def validate_line_counts(cls, v: int) -> int:
        """Validate line counts are in valid range."""
        is_valid, error = validate_integer_range(v, 1, 30, "Line count")
        if not is_valid:
            raise ValueError(error)
        return v
    
    @field_validator('calc_extra_pages')
    @classmethod
    def validate_extra_pages(cls, v: int) -> int:
        """Validate extra pages count."""
        is_valid, error = validate_integer_range(v, 0, 3, "Extra pages")
        if not is_valid:
            raise ValueError(error)
        return v
    
    class Config:
        str_strip_whitespace = True


class ExperimentUpdateSchema(ExperimentSchema):
    """
    Experiment update schema.
    
    Inherits all fields from ExperimentSchema.
    Used for PATCH updates where all fields are optional.
    """
    pass


class BulkExperimentSchema(BaseModel):
    """Schema for CSV bulk import of experiments."""
    
    # Required fields
    experiment_number: str = Field(..., max_length=50)
    experiment_title: str = Field(..., max_length=300)
    
    # Optional fields (same as ExperimentSchema)
    date: Optional[str] = Field(None, max_length=100)
    aim: Optional[str] = None
    requirements: Optional[str] = None
    theory: Optional[str] = None
    procedure: Optional[str] = None
    observation_text: Optional[str] = None
    calculation: Optional[str] = None
    result: Optional[str] = None
    conclusion: Optional[str] = None
    
    # Toggles (with defaults for CSV import)
    include_theory: bool = True
    include_observation: bool = True
    include_calculation: bool = True
    include_conclusion: bool = True
    include_study_questions: bool = True
    include_references: bool = False
    
    # Line counts (with defaults)
    result_lines: int = 4
    conclusion_lines: int = 3
    reference_lines: int = 4
    calc_extra_pages: int = 0
    
    @field_validator('experiment_number', 'experiment_title')
    @classmethod
    def validate_required(cls, v: str) -> str:
        """Ensure required fields are not empty."""
        v = v.strip() if v else ''
        if not v:
            raise ValueError('This field is required for CSV import')
        return v
    
    class Config:
        str_strip_whitespace = True


