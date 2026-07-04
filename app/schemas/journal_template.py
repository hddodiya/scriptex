"""
app/schemas/journal_template.py — Journal template validation schema.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator, model_validator


_TOGGLE_FIELDS = (
    'include_theory', 'include_observation', 'include_calculation',
    'include_conclusion', 'include_study_questions', 'include_references',
    'include_reaction', 'include_requirements', 'include_procedure',
    'include_data_tables', 'include_graph', 'include_result',
)


class JournalTemplateSchema(BaseModel):
    """Validation for journal template create / update."""

    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None)
    program_id: Optional[int] = Field(None, gt=0)

    # Section toggles — default True for common sections
    include_theory:          bool = True
    include_observation:     bool = True
    include_calculation:     bool = True
    include_conclusion:      bool = True
    include_study_questions: bool = True
    include_references:      bool = False
    include_reaction:        bool = False
    include_requirements:    bool = True
    include_procedure:       bool = True
    include_data_tables:     bool = True
    include_graph:           bool = True
    include_result:          bool = True

    # Line / page counts
    result_lines:     int = Field(4, ge=0, le=20)
    conclusion_lines: int = Field(3, ge=0, le=20)
    reference_lines:  int = Field(4, ge=0, le=20)
    calc_extra_pages: int = Field(0, ge=0, le=10)

    @model_validator(mode='before')
    @classmethod
    def normalise_checkboxes(cls, data: dict) -> dict:
        """
        HTML checkboxes send 'on' when checked and nothing when unchecked.
        Normalise so that any truthy string → True and absent key → False.
        """
        for field in _TOGGLE_FIELDS:
            raw = data.get(field)
            if isinstance(raw, bool):
                data[field] = raw
            elif isinstance(raw, str):
                data[field] = raw.lower() in ('on', 'true', '1', 'yes')
            else:
                # Key absent (unchecked checkbox) → False
                data[field] = False
        return data

    @field_validator('program_id', mode='before')
    @classmethod
    def empty_to_none(cls, v):
        """Convert empty string program_id to None."""
        if v == '' or v is None:
            return None
        return v

    class Config:
        str_strip_whitespace = True
