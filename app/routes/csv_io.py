"""app/routes/csv_io.py — CSV import / export blueprint.

Routes
------
GET   /journal/<journal_id>/sample.csv   Download a pre-filled sample CSV.
POST  /journal/<journal_id>/upload-csv   Parse uploaded CSV, bulk-create experiments.
GET   /journal/<journal_id>/export.csv   Export experiments as CSV.

CSV column reference
--------------------
Required columns (upload will fail a row if these are blank):
    experiment_number, experiment_title

Optional text columns:
    date, aim, requirements, theory, procedure, observation_text,
    calculation, result, conclusion

Optional boolean columns (yes/true/1 = True):
    include_theory, include_observation, include_calculation,
    include_conclusion, include_study_questions, include_references

Optional integer columns:
    result_lines (1-30), conclusion_lines (1-30),
    reference_lines (1-30), calc_extra_pages (0-3)

Unknown columns are silently ignored.
"""

from __future__ import annotations

import csv
import io
import json
import re as _re
from typing import Optional

from flask import (Blueprint, request, redirect, url_for,
                   flash, Response, current_app, abort)
from flask_login import login_required, current_user

from ..extensions import db
from ..models import Journal, Experiment
from app.services import JournalService
from app.core.security import sanitize_latex_raw


def _get_accessible_journal_or_403(journal_id: int) -> Journal:
    """Return journal if current_user can access it, else abort 403."""
    svc = JournalService()
    if not svc.can_access(journal_id, current_user.id):
        abort(403)
    return svc.get_journal(journal_id)

csv_bp = Blueprint('csv_io', __name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# All columns that appear in the sample CSV, in display order.
TEXT_COLS = [
    'experiment_number',
    'experiment_title',
    'date',
    'aim',
    'requirements',
    'formulation',
    'theory',
    'procedure',
    'observation_text',
    'calculation',
    'result',
    'conclusion',
]

BOOL_COLS = [
    'include_theory',
    'include_observation',
    'include_calculation',
    'include_conclusion',
    'include_study_questions',
    'include_references',
]

INT_COLS = [
    'result_lines',
    'conclusion_lines',
    'reference_lines',
    'calc_extra_pages',
]

# Sensible defaults that mirror the model defaults
BOOL_DEFAULTS = {
    'include_theory':          True,
    'include_observation':     True,
    'include_calculation':     True,
    'include_conclusion':      True,
    'include_study_questions': True,
    'include_references':      False,
}

INT_DEFAULTS = {
    'result_lines':     7,
    'conclusion_lines': 6,
    'reference_lines':  2,
    'calc_extra_pages': 0,
}

INT_CLAMPS = {
    'result_lines':     (1, 30),
    'conclusion_lines': (1, 30),
    'reference_lines':  (1, 30),
    'calc_extra_pages': (0, 3),
}

# JSON columns — stored as JSON strings in one CSV cell each.
# On export the raw JSON is written; on import it is used as-is if valid,
# otherwise defaults to '[]'.  Including all structured fields here ensures
# a round-trip export → import preserves procedure steps, observations, etc.
JSON_COLS = [
    'tables_json',
    'procedure_json',
    'observation_json',
    'study_questions_json',
    'formulation_tables_json',
]

ALL_COLS = TEXT_COLS + BOOL_COLS + INT_COLS + JSON_COLS


def _parse_bool(value: str, default: bool) -> bool:
    """'yes', 'true', '1' (case-insensitive) -> True; else default."""
    if value is None or value.strip() == '':
        return default
    return value.strip().lower() in ('yes', 'true', '1')


def _parse_int(value: str, default: int, lo: int, hi: int) -> int:
    """Parse and clamp an integer field; return default on bad input."""
    try:
        return max(lo, min(int(str(value).strip()), hi))
    except (ValueError, TypeError):
        return default


def _procedure_text_to_json(text: str) -> str:
    """Convert plain-text procedure (newline-separated steps) into procedure_json.

    Handles numbering prefixes like ``1.``, ``1)``, ``Step 1:`` etc.

    Args:
        text: Newline-delimited procedure text.

    Returns:
        JSON string, e.g. ``'[{"text": "Step one"}, {"text": "Step two"}]'``.
    """
    if not text or not text.strip():
        return '[]'
    points: list[dict[str, str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        line = _re.sub(r'^(?:\(?\d+[.):]|\d+\)\s*|[Ss]tep\s*\d+[.:)]\s*)', '', line).strip()
        if line:
            points.append({'text': line})
    return json.dumps(points)


def _sample_rows():
    """Return two illustrative data rows for the sample CSV."""
    return [
        {
            'experiment_number':   '1',
            'experiment_title':    'Determination of Melting Point',
            'date':                '01/07/2025',
            'aim':                 'To determine the melting point of the given substance.',
            'requirements':        'Melting point apparatus, capillary tubes, thermometer',
            'theory':              'Melting point is the temperature at which a solid changes to liquid.',
            'procedure':           '1. Fill capillary tube with sample.\n2. Heat slowly and record temperature.',
            'observation_text':    'Melting point observed: 120-122 degrees C',
            'calculation':         '',
            'result':              'Melting point of the substance is 121 degrees C.',
            'conclusion':          'The substance is pure as the melting point is sharp.',
            'include_theory':      'yes',
            'include_observation': 'yes',
            'include_calculation': 'no',
            'include_conclusion':  'yes',
            'include_study_questions': 'yes',
            'include_references':  'no',
            'result_lines':        '7',
            'conclusion_lines':    '6',
            'reference_lines':     '2',
            'calc_extra_pages':    '0',
            'tables_json':         '[{"title": "Melting Point Readings", "headers": ["Trial", "Onset (\u00b0C)", "End (\u00b0C)"], "rows": [["1", "120", "122"], ["2", "121", "123"]]}]',
        },
        {
            'experiment_number':   '2',
            'experiment_title':    'Acid-Base Titration',
            'date':                '08/07/2025',
            'aim':                 'To determine the strength of HCl using NaOH.',
            'requirements':        'Burette, conical flask, phenolphthalein indicator, NaOH, HCl',
            'theory':              'Neutralisation reaction: HCl + NaOH -> NaCl + H2O',
            'procedure':           '1. Pipette 20 mL HCl into flask.\n2. Add indicator.\n3. Titrate with NaOH.',
            'observation_text':    'Burette reading initial: 0.00 mL, final: 18.50 mL',
            'calculation':         'Strength = (N1 x V1) / V2',
            'result':              'Strength of HCl = 0.0925 N',
            'conclusion':          'The given HCl solution has a normality of 0.0925 N.',
            'include_theory':      'yes',
            'include_observation': 'yes',
            'include_calculation': 'yes',
            'include_conclusion':  'yes',
            'include_study_questions': 'yes',
            'include_references':  'no',
            'result_lines':        '7',
            'conclusion_lines':    '6',
            'reference_lines':     '2',
            'calc_extra_pages':    '1',
            'tables_json':         '[{"title": "Titration Readings", "headers": ["Trial", "Initial (mL)", "Final (mL)", "Volume Used (mL)"], "rows": [["1", "0.00", "18.50", "18.50"], ["2", "0.00", "18.40", "18.40"]]}]',
        },
    ]


# ---------------------------------------------------------------------------
# Upload helpers (decomposed from upload_csv for SRP)
# ---------------------------------------------------------------------------

def _validated_csv_reader(journal_id: int) -> Optional[csv.DictReader]:
    """Validate the uploaded CSV file and return a ``DictReader``.

    Flashes user-facing errors and returns ``None`` on failure.
    """
    f = request.files.get('csv_file')
    if not f or f.filename == '':
        flash('No file selected. Please choose a CSV file to upload.', 'danger')
        return None

    if not f.filename.lower().endswith('.csv'):
        flash('Invalid file type. Only .csv files are accepted.', 'danger')
        return None

    try:
        stream = io.StringIO(f.stream.read().decode('utf-8-sig'))
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            flash('The CSV file appears to be empty or has no header row.', 'danger')
            return None
        reader.fieldnames = [h.strip().lower() for h in reader.fieldnames]
        return reader
    except UnicodeDecodeError:
        flash('Could not read the file. Please save the CSV as UTF-8 and try again.', 'danger')
        return None


def _build_experiment_from_row(
    row: dict[str, str],
    journal_id: int,
    order_index: int,
    line_num: int,
    warnings: list[str],
) -> Experiment:
    """Construct an ``Experiment`` from a single normalised CSV row."""
    exp = Experiment(journal_id=journal_id, order_index=order_index)

    for col in TEXT_COLS:
        setattr(exp, col, sanitize_latex_raw(row.get(col, '')))

    for col in BOOL_COLS:
        setattr(exp, col, _parse_bool(row.get(col), BOOL_DEFAULTS[col]))

    for col in INT_COLS:
        lo, hi = INT_CLAMPS[col]
        setattr(exp, col, _parse_int(row.get(col), INT_DEFAULTS[col], lo, hi))

    # Structured JSON fields — prefer the stored JSON column from an export
    # over the plain-text procedure column so round-trips are lossless.
    exported_proc_json = row.get('procedure_json', '').strip()
    if exported_proc_json:
        exp.procedure_json = _parse_tables_json(exported_proc_json, line_num, warnings) or '[]'
    else:
        exp.procedure_json = _procedure_text_to_json(row.get('procedure', '').strip())

    exp.observation_json = _parse_tables_json(row.get('observation_json', ''), line_num, warnings) or '[]'
    exp.study_questions_json = _parse_tables_json(row.get('study_questions_json', ''), line_num, warnings) or '[]'
    exp.tables_json = _parse_tables_json(row.get('tables_json', ''), line_num, warnings)
    exp.formulation_tables_json = _parse_tables_json(row.get('formulation_tables_json', ''), line_num, warnings) or '[]'

    return exp


def _parse_tables_json(raw: str, line_num: int, warnings: list[str]) -> str:
    """Parse and validate tables_json from a CSV cell."""
    raw = raw.strip()
    if not raw:
        return '[]'
    try:
        parsed = json.loads(raw)
        return json.dumps(parsed if isinstance(parsed, list) else [])
    except (ValueError, TypeError):
        warnings.append(f'Row {line_num}: tables_json was not valid JSON and was ignored.')
        return '[]'


def _commit_and_flash(
    journal_id: int, created: int, skipped: int, warnings: list[str],
) -> None:
    """Commit the DB transaction and flash summary messages."""
    if created == 0:
        db.session.rollback()
        flash('No valid experiments found in the CSV. Nothing was imported.', 'warning')
    else:
        db.session.commit()
        parts = [f'{created} experiment{"s" if created != 1 else ""} imported successfully.']
        if skipped:
            parts.append(f'{skipped} row{"s" if skipped != 1 else ""} skipped.')
        parts.append('Procedure steps were auto-converted from text to numbered points.')
        flash(' '.join(parts), 'success')

    for w in warnings[:5]:
        flash(w, 'warning')
    if len(warnings) > 5:
        flash(f'... and {len(warnings) - 5} more rows had issues.', 'warning')


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@csv_bp.route('/journal/<int:journal_id>/sample.csv')
@login_required
def download_sample(journal_id: int):
    """
    Stream a sample CSV file the user can fill in and re-upload.
    The journal_id is used only to build the correct upload URL in the
    file's first comment row.
    """
    journal = _get_accessible_journal_or_403(journal_id)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=ALL_COLS,
                            lineterminator='\n', extrasaction='ignore')
    writer.writeheader()
    for row in _sample_rows():
        writer.writerow(row)

    csv_bytes = output.getvalue().encode('utf-8-sig')   # utf-8-sig adds BOM for Excel
    return Response(
        csv_bytes,
        mimetype='text/csv',
        headers={
            'Content-Disposition': 'attachment; filename="sample_experiments.csv"',
            'Content-Length': str(len(csv_bytes)),
        },
    )


@csv_bp.route('/journal/<int:journal_id>/upload-csv', methods=['POST'])
@login_required
def upload_csv(journal_id: int):
    """Parse an uploaded CSV and bulk-create Experiment rows."""
    journal = _get_accessible_journal_or_403(journal_id)

    reader = _validated_csv_reader(journal_id)
    if reader is None:
        return redirect(url_for('journals.view', id=journal_id))

    max_order = (
        db.session.query(db.func.max(Experiment.order_index))
        .filter_by(journal_id=journal_id)
        .scalar()
    ) or 0

    created = 0
    skipped = 0
    warnings: list[str] = []

    for line_num, row in enumerate(reader, start=2):
        # Guard against malformed CSV rows that produce a None key (e.g. a
        # trailing comma adds an extra column with key=None in DictReader).
        row = {k.strip().lower(): (v.strip() if v else '') for k, v in row.items() if k is not None}

        exp_num = row.get('experiment_number', '').strip()
        exp_title = row.get('experiment_title', '').strip()

        if not exp_num and not exp_title:
            skipped += 1
            warnings.append(
                f'Row {line_num}: skipped (both experiment_number and experiment_title are empty).'
            )
            continue

        max_order += 1
        exp = _build_experiment_from_row(row, journal_id, max_order, line_num, warnings)
        db.session.add(exp)
        created += 1

    _commit_and_flash(journal_id, created, skipped, warnings)
    return redirect(url_for('journals.view', id=journal_id))


@csv_bp.route('/journal/<int:journal_id>/export.csv')
@login_required
def export_experiments(journal_id: int):
    """
    Export all experiments in a journal as a CSV file.

    The output format matches the import format so files can be round-tripped:
    import → edit → re-import (to a different journal) without data loss.
    Tables are included as a JSON string in the ``tables_json`` column.
    """
    # RBAC: students cannot export CSV
    if not current_user.is_teacher:
        abort(403)

    journal = _get_accessible_journal_or_403(journal_id)

    exps = (
        Experiment.query
        .filter_by(journal_id=journal_id)
        .order_by(Experiment.order_index)
        .all()
    )

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=ALL_COLS,
                            lineterminator='\n', extrasaction='ignore')
    writer.writeheader()

    for exp in exps:
        row = {}
        for col in TEXT_COLS:
            row[col] = getattr(exp, col, '') or ''
        for col in BOOL_COLS:
            row[col] = 'yes' if getattr(exp, col, False) else 'no'
        for col in INT_COLS:
            row[col] = str(getattr(exp, col, 0) or 0)
        for col in JSON_COLS:
            row[col] = getattr(exp, col, None) or '[]'
        writer.writerow(row)

    csv_bytes = output.getvalue().encode('utf-8-sig')
    safe_title = ''.join(
        c if c.isalnum() or c in '-_ ' else '_'
        for c in (journal.title or 'journal')
    )[:40].strip()
    filename = f"{safe_title}_experiments.csv"
    return Response(
        csv_bytes,
        mimetype='text/csv',
        headers={
            'Content-Disposition': f'attachment; filename="{filename}"',
            'Content-Length': str(len(csv_bytes)),
        },
    )