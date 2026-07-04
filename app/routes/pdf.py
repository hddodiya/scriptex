"""
app/routes/pdf.py — PDF generation routes.

Handles journal PDF export and preview.
Uses the updated direct Jinja-to-LaTeX PDFService.
"""

import io
import os
import re
import shutil
import tempfile
from flask import (
    Blueprint, send_file, flash, redirect,
    url_for, current_app, render_template
)
from flask_login import login_required, current_user

from app.services import JournalService
from app.infrastructure import PDFService
from app.extensions import limiter

pdf_bp = Blueprint('pdf', __name__)


def _generate_pdf_to_memory(journal, output_filename: str, experiments=None):
    """
    Generate a PDF into an isolated temp directory, read it into memory,
    then delete the temp directory. Returns (BytesIO, error_str).

    Using a per-request temp directory prevents WinError 32:
    pdflatex can never collide with a previously-open file because
    every request gets its own fresh directory.

    Pass `experiments` to render only a subset (e.g. a single practical).
    """
    tmp_dir = tempfile.mkdtemp(prefix='scriptex_pdf_')
    
    # ── UPDATED LINE: Point strictly to the isolated infrastructure template folder ──
    template_dir = os.path.join(current_app.root_path, 'infrastructure', 'pdf', 'templates')
    
    try:
        service = PDFService(
            output_dir=tmp_dir,
            template_dir=template_dir,
            keep_intermediates=False,
        )
        pdf_path, error = service.generate_pdf(
            journal=journal,
            output_filename=output_filename,
            experiments=experiments,
        )
        if error:
            return None, error
        with open(pdf_path, 'rb') as f:
            return io.BytesIO(f.read()), None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@pdf_bp.route('/journal/<int:id>/pdf')
@login_required
@limiter.limit('6 per minute')
def export(id: int):
    """Export journal as PDF (download)."""
    journal_service = JournalService()

    # Check access
    if not journal_service.can_access(id, current_user.id):
        flash('You do not have access to this journal.', 'danger')
        return redirect(url_for('journals.index'))

    journal = journal_service.get_journal(id)

    pdf_data, error = _generate_pdf_to_memory(
        journal, f'journal_{id}'
    )

    if error:
        # Note: pdf_error.html MUST still exist in your main app/templates folder
        # because it is a web view rendered by Flask, not a LaTeX document.
        return render_template(
            'pdf_error.html',
            journal=journal,
            error=error,
            log=error
        ), 500

    safe_title = re.sub(r'[^\w\s-]', '', journal.title).strip().replace(' ', '_')
    return send_file(
        pdf_data,
        as_attachment=True,
        download_name=f'{safe_title}.pdf',
        mimetype='application/pdf',
    )


@pdf_bp.route('/journal/<int:id>/pdf/preview')
@login_required
@limiter.limit('6 per minute')
def preview(id: int):
    """Preview journal PDF (inline browser viewer)."""
    journal_service = JournalService()

    # Check access
    if not journal_service.can_access(id, current_user.id):
        flash('You do not have access to this journal.', 'danger')
        return redirect(url_for('journals.index'))

    journal = journal_service.get_journal(id)

    # Generate PDF
    pdf_data, error = _generate_pdf_to_memory(
        journal, f'journal_{id}_preview'
    )

    if error:
        return render_template(
            'pdf_error.html',
            journal=journal,
            error=error,
            log=error
        ), 500

    return send_file(
        pdf_data,
        as_attachment=False,
        mimetype='application/pdf',
    )


@pdf_bp.route('/experiment/<int:id>/pdf')
@login_required
@limiter.limit('6 per minute')
def export_experiment(id: int):
    """Export a single experiment as a standalone PDF."""
    from app.services import ExperimentService
    journal_service = JournalService()
    exp_service = ExperimentService()

    experiment = exp_service.get_experiment(id)

    if not journal_service.can_access(experiment.journal_id, current_user.id):
        flash('You do not have access to this experiment.', 'danger')
        return redirect(url_for('journals.index'))

    journal = journal_service.get_journal(experiment.journal_id)

    pdf_data, error = _generate_pdf_to_memory(
        journal,
        f'experiment_{id}',
        experiments=[experiment],
    )

    if error:
        return render_template(
            'pdf_error.html', journal=journal, error=error, log=error
        ), 500

    safe_title = re.sub(
        r'[^\w\s-]', '', experiment.experiment_title or f'Experiment_{id}'
    ).strip().replace(' ', '_')
    return send_file(
        pdf_data,
        as_attachment=True,
        download_name=f'{safe_title}.pdf',
        mimetype='application/pdf',
    )


@pdf_bp.route('/pdf/check-dependencies')
@login_required
def check_dependencies():
    """Check if PDF generation dependencies are installed.

    M-08: Wrapped in try/except so any misconfiguration returns a structured
    JSON error rather than an unhandled 500.
    """
    from flask import jsonify
    try:
        pdf_service = PDFService()
        deps = pdf_service.check_dependencies()
        return jsonify({
            'pandoc': deps.get('pandoc', False),
            'pdflatex': deps.get('pdflatex', False),
            'ready': deps.get('ready', False),
        }), 200
    except Exception:
        from app.core.logging_config import get_logger as _gl
        _gl(__name__).exception('Failed to check PDF dependencies')
        return jsonify({
            'pandoc': False,
            'pdflatex': False,
            'ready': False,
            'error': 'Dependency check failed. Check server logs.',
        }), 500