"""app/routes/journals.py — Journal management routes.

Handles journal listing, creation, viewing, and collaboration.
Uses JournalService for business logic.
"""

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, current_app, jsonify
)
from flask_login import login_required, current_user
from pydantic import ValidationError

from app.services import JournalService, AcademicService
from app.schemas import CreateJournalSchema, AddCollaboratorSchema
from app.core import ResourceConflictError, AuthorizationError

journals_bp = Blueprint('journals', __name__)


def get_journal_service() -> JournalService:
    """Build a ``JournalService`` wired to the current app's storage."""
    from app.routes._helpers import _build_storage
    return JournalService(storage=_build_storage())


@journals_bp.route('/', methods=['GET', 'POST'])
@login_required
def index():
    """Home page - list journals and create new."""
    journal_service = get_journal_service()
    academic_service = AcademicService()
    
    if request.method == 'POST':
        # RBAC: only teachers may create journals
        if not current_user.is_teacher:
            flash('Only teachers can create journals.', 'danger')
            return redirect(url_for('journals.index'))

        try:
            # Validate input
            data = CreateJournalSchema(**request.form.to_dict())
            
            # Get logo file if uploaded
            logo_file = request.files.get('logo_image')
            
            # Create journal
            journal = journal_service.create_journal(
                user_id=current_user.id,
                data=data,
                logo_file=logo_file,
            )
            
            flash('Journal created successfully!', 'success')
            return redirect(url_for('journals.view', id=journal.id))
            
        except ValidationError as e:
            for error in e.errors():
                field = error['loc'][0] if error['loc'] else 'form'
                message = error['msg']
                flash(f'{field.capitalize()}: {message}', 'danger')
        
        except Exception as e:
            flash(f'Failed to create journal: {str(e)}', 'danger')

    # Pagination query params — safe defaults, hard caps to prevent abuse
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    if page < 1:
        page = 1
    # m-02: Also enforce a minimum of 1 to prevent ZeroDivisionError in ceil().
    if per_page < 1:
        per_page = 1
    if per_page > 50:
        per_page = 50

    # Get paginated journals
    pagination = journal_service.get_accessible_journals_paginated(
        current_user.id, page, per_page
    )

    # Get programs for dropdown
    programs = academic_service.list_programs()

    return render_template(
        'index.html',
        pagination=pagination,
        programs=programs,
    )


@journals_bp.route('/journal/<int:id>')
@login_required
def view(id: int):
    """View journal details and experiments."""
    journal_service = get_journal_service()
    
    # Check access
    if not journal_service.can_access(id, current_user.id):
        flash('You do not have access to this journal.', 'danger')
        return redirect(url_for('journals.index'))
    
    journal = journal_service.get_journal(id)
    is_owner = journal_service.is_owner(id, current_user.id)
    collaborators = journal_service.get_collaborators(id)
    user_journals = journal_service.get_accessible_journals(current_user.id)

    return render_template(
        'journal.html',
        journal=journal,
        is_owner=is_owner,
        collaborators=collaborators,
        experiments=journal.experiments,
        user_journals=user_journals,
    )


@journals_bp.route('/journal/<int:id>/delete', methods=['POST'])
@login_required
def delete(id: int):
    """Delete journal."""
    journal_service = get_journal_service()

    # RBAC: students cannot delete journals
    if not current_user.is_teacher:
        flash('Students cannot delete journals.', 'danger')
        return redirect(url_for('journals.view', id=id))

    # Check ownership
    if not journal_service.is_owner(id, current_user.id):
        flash('Only the journal owner can delete it.', 'danger')
        return redirect(url_for('journals.view', id=id))
    
    try:
        # M-02: Fetch the journal first, then check ownership on the loaded
        # object. This collapses the TOCTOU gap where two separate queries
        # (is_owner + get_journal) could operate on stale/changed state.
        journal = journal_service.get_journal(id)
        if journal.user_id != current_user.id:
            flash('Only the journal owner can delete it.', 'danger')
            return redirect(url_for('journals.view', id=id))

        journal_service.delete_journal(journal)
        
        flash('Journal deleted successfully.', 'success')
        return redirect(url_for('journals.index'))
        
    except Exception:
        from app.core.logging_config import get_logger as _gl
        _gl(__name__).exception('Failed to delete journal id=%s', id)
        flash('Failed to delete journal. Please try again.', 'danger')
        return redirect(url_for('journals.view', id=id))


@journals_bp.route('/journal/<int:id>/collaborators/add', methods=['POST'])
@login_required
def add_collaborator(id: int):
    """Add collaborator to journal."""
    journal_service = get_journal_service()
    
    # Check ownership
    if not journal_service.is_owner(id, current_user.id):
        flash('Only the journal owner can add collaborators.', 'danger')
        return redirect(url_for('journals.view', id=id))
    
    try:
        # Validate input
        data = AddCollaboratorSchema(**request.form.to_dict())
        
        journal = journal_service.get_journal(id)
        journal_service.add_collaborator(journal, data, current_user.id)
        
        flash(f'Added {data.collaborator_email} as a collaborator.', 'success')
        
    except ValidationError as e:
        for error in e.errors():
            flash(error['msg'], 'danger')
    
    except (ResourceConflictError, AuthorizationError) as e:
        flash(str(e), 'danger')
    
    except Exception as e:
        flash(f'Failed to add collaborator: {str(e)}', 'danger')
    
    return redirect(url_for('journals.view', id=id))


@journals_bp.route('/journal/<int:id>/collaborators/<int:user_id>/remove', methods=['POST'])
@login_required
def remove_collaborator(id: int, user_id: int):
    """Remove collaborator from journal."""
    journal_service = get_journal_service()
    
    # Check ownership
    if not journal_service.is_owner(id, current_user.id):
        flash('Only the journal owner can remove collaborators.', 'danger')
        return redirect(url_for('journals.view', id=id))
    
    try:
        journal = journal_service.get_journal(id)
        removed = journal_service.remove_collaborator(journal, user_id, current_user.id)
        
        if removed:
            flash('Collaborator removed.', 'success')
        else:
            flash('Collaborator not found.', 'warning')
        
    except AuthorizationError as e:
        flash(str(e), 'danger')
    
    except Exception as e:
        flash(f'Failed to remove collaborator: {str(e)}', 'danger')
    
    return redirect(url_for('journals.view', id=id))


@journals_bp.route('/journal/<int:id>/reorder', methods=['POST'])
@login_required
def reorder_experiments(id: int):
    """Reorder experiments (AJAX endpoint)."""
    journal_service = get_journal_service()
    
    # Check ownership
    if not journal_service.is_owner(id, current_user.id):
        return jsonify({'error': 'Unauthorized'}), 403
    
    try:
        from app.services import ExperimentService
        from app.schemas import ReorderExperimentsSchema
        
        # Get new order from request
        data = ReorderExperimentsSchema(**(request.get_json(silent=True) or {}))
        
        # Reorder
        exp_service = ExperimentService()
        exp_service.reorder_experiments(id, data)
        
        return jsonify({'status': 'ok'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400