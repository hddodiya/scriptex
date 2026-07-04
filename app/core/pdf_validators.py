"""app/core/pdf_validators.py — Pre-flight validation for PDF generation.

Validates journals and experiments before they reach the LaTeX compiler,
catching dangerous commands, oversized fields, and corrupt JSON early.
"""

import json
from typing import Optional

from app.models import Journal, Experiment

# Maximum character length for large rich-text fields.
MAX_FIELD_LENGTH: int = 50_000

# LaTeX commands that can execute arbitrary code or read files from disk.
# frozenset for O(1) membership checks when scanning text.
_DANGEROUS_COMMANDS: frozenset[str] = frozenset({
    "\\input", "\\include", "\\write18", "\\write",
    "\\openout", "\\openin",
    "\\def", "\\edef", "\\gdef", "\\xdef", "\\let",
    "\\newcommand", "\\renewcommand",
})

# Text fields inspected for dangerous commands.
_TEXT_FIELD_NAMES: tuple[str, ...] = (
    "aim", "theory", "procedure", "result",
    "conclusion", "calculation", "observation_text", "requirements",
    "reaction", "formulation",  # previously missed — both render into LaTeX
)

# Fields subject to overflow-length protection.
_LENGTH_CHECK_FIELDS: tuple[str, ...] = (
    "theory", "procedure", "result", "observation_text",
)

# JSON fields and their attribute names.
_JSON_FIELD_NAMES: tuple[str, ...] = (
    "tables_json", "procedure_json", "observation_json", "study_questions_json",
    "formulation_tables_json",  # previously missing — corrupt JSON caused a 500 mid-render
)


def validate_journal(
    journal: Journal,
) -> tuple[bool, Optional[str], Optional[int]]:
    """Validate a journal and all its experiments before PDF generation.

    Args:
        journal: Journal instance to validate.

    Returns:
        Tuple of ``(is_valid, error_message, failed_experiment_id)``.
    """
    if not journal:
        return False, "Journal is None", None

    if not journal.experiments:
        return False, "Journal has no experiments", None

    for exp in journal.experiments:
        valid, error = validate_experiment(exp)
        if not valid:
            return False, error, getattr(exp, "id", None)

    return True, None, None


def validate_experiment(exp: Experiment) -> tuple[bool, Optional[str]]:
    """Validate a single experiment entry.

    Args:
        exp: Experiment instance to validate.

    Returns:
        Tuple of ``(is_valid, error_message)``.
    """
    # m-03: Only experiment_title is mandatory for PDF; experiment_number is
    # optional in the UI (nullable in the DB), so blocking PDF for a missing
    # number creates a frustrating UX for valid data.
    if not exp.experiment_title:
        return False, "Missing experiment title"

    error = _check_dangerous_commands(exp)
    if error:
        return False, error

    error = _check_field_lengths(exp)
    if error:
        return False, error

    error = _check_json_fields(exp)
    if error:
        return False, error

    error = _check_table_structure(exp)
    if error:
        return False, error

    return True, None


# ── Private helpers ───────────────────────────────────────────────────────

def _check_dangerous_commands(exp: Experiment) -> Optional[str]:
    """Return an error string if any text or JSON field contains a blocked LaTeX command."""
    for attr in _TEXT_FIELD_NAMES:
        value = getattr(exp, attr, None)
        if not value:
            continue
        text = str(value)
        for cmd in _DANGEROUS_COMMANDS:
            if cmd in text:
                return f"Dangerous LaTeX command detected: {cmd}"

    # Also scan inside JSON fields — an attacker can embed \write18 or \input
    # in table headers/rows and bypass the text-field check entirely.
    for name in _JSON_FIELD_NAMES:
        raw = getattr(exp, name, None)
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        _scan_json_value(parsed, _DANGEROUS_COMMANDS)
        flat_text = json.dumps(parsed)
        for cmd in _DANGEROUS_COMMANDS:
            if cmd in flat_text:
                return f"Dangerous LaTeX command detected in {name}: {cmd}"

    return None


def _scan_json_value(obj: object, commands: frozenset) -> None:  # pragma: no cover
    """Stub retained for API compatibility. Scanning is done via json.dumps."""
    # m-04: Originally a no-op. JSON scanning is performed by the caller via
    # json.dumps(parsed); this function is kept only so existing call sites do
    # not break, but it performs no work.
    pass


def _check_field_lengths(exp: Experiment) -> Optional[str]:
    """Return an error string if any large-text field exceeds *MAX_FIELD_LENGTH*."""
    for attr in _LENGTH_CHECK_FIELDS:
        value = getattr(exp, attr, None)
        if value and len(str(value)) > MAX_FIELD_LENGTH:
            return "Field too large (possible LaTeX overflow)"
    return None


def _check_json_fields(exp: Experiment) -> Optional[str]:
    """Return an error string if any JSON field is not parseable."""
    for name in _JSON_FIELD_NAMES:
        value = getattr(exp, name, None)
        if value:
            try:
                json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return f"Invalid JSON in {name}"
    return None


def _check_table_structure(exp: Experiment) -> Optional[str]:
    """Return an error string if ``tables_json`` has an invalid structure."""
    if not exp.tables_json:
        return None
    try:
        tables = json.loads(exp.tables_json)
    except (json.JSONDecodeError, TypeError):
        return "Corrupt table data"

    if not isinstance(tables, list):
        return "tables_json must be a JSON array"
    if any(not isinstance(t, dict) for t in tables):
        return "Each table entry must be a JSON object"
    return None
