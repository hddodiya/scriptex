"""app/routes/experiments.py — Experiment management routes.

Handles experiment creation, editing, and deletion.
Uses ExperimentService for business logic.
"""

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, current_app
)
from flask_login import login_required, current_user
from pydantic import ValidationError

from app.services import ExperimentService, JournalService
from app.schemas import ExperimentSchema
# Import from _helpers directly (not from app.routes) to avoid circular import:
# app/routes/__init__.py imports experiment.py, so experiment.py cannot import
# back from app/routes/__init__.py without triggering a circular import.
from app.routes._helpers import _safe_referrer, _build_storage

experiments_bp = Blueprint('experiments', __name__)

# All boolean toggle fields on ExperimentSchema.  HTML checkboxes only send a
# value when *checked*; unchecked checkboxes are completely absent from the
# form data.  Pydantic would then fall back to the field's default (usually
# True), silently re-enabling every toggle the user turned off.  We therefore
# need to explicitly set absent checkboxes to False before constructing the
# schema.
_BOOLEAN_TOGGLE_FIELDS: tuple[str, ...] = (
    'include_theory', 'include_observation', 'include_calculation',
    'include_conclusion', 'include_study_questions', 'include_references',
    'include_reaction', 'include_requirements', 'include_procedure',
    'include_data_tables', 'include_graph', 'include_result',
    'include_formulation',
    'latex_theory', 'latex_observation', 'latex_calculation',
    'latex_result', 'latex_tables', 'latex_requirements',
    'latex_reaction', 'latex_procedure', 'latex_formulation',
)


def _resolve_checkboxes(form_dict: dict) -> dict:
    """Convert HTML checkbox presence/absence into explicit booleans.

    A checked checkbox sends ``"on"`` (truthy); an unchecked one sends
    nothing.  This helper ensures every known toggle field is present in the
    dict with a proper ``True`` / ``False`` value so that Pydantic defaults
    never silently override the user's intent.
    """
    for field in _BOOLEAN_TOGGLE_FIELDS:
        raw = form_dict.get(field)
        if raw is None:
            # Checkbox was unchecked → explicitly False
            form_dict[field] = False
        else:
            # Checkbox was checked → normalize to True
            form_dict[field] = raw in ('on', 'true', 'True', '1', True)
    return form_dict


def get_experiment_service() -> ExperimentService:
    """Build an ``ExperimentService`` wired to the current app's storage."""
    return ExperimentService(storage=_build_storage())

@experiments_bp.route('/experiment/<int:journal_id>', methods=['GET', 'POST'])
@experiments_bp.route('/experiment/<int:journal_id>/<int:exp_id>', methods=['GET', 'POST'])
@login_required
def experiment_form(journal_id: int, exp_id: int = None):
    """Create or edit experiment."""
    journal_service = JournalService()
    exp_service = get_experiment_service()
    
    # Check journal access
    if not journal_service.can_access(journal_id, current_user.id):
        flash('You do not have access to this journal.', 'danger')
        return redirect(url_for('journals.index'))
    
    journal = journal_service.get_journal(journal_id)

    # Get experiment if editing
    experiment = None
    if exp_id:
        experiment = exp_service.get_experiment(exp_id)

        # Verify experiment belongs to journal
        if experiment.journal_id != journal_id:
            flash('Experiment does not belong to this journal.', 'danger')
            return redirect(url_for('journals.view', id=journal_id))

    # For NEW experiments: load template defaults from the journal's program
    template_defaults = None
    if not experiment and journal.template_id:
        from app.repositories.journal_template_repository import JournalTemplateRepository
        template_defaults = JournalTemplateRepository().get(journal.template_id)
    
    if request.method == 'POST':
        # C-06: Only teachers (and admins) may create new experiments.
        # Collaborating students can still open the form to edit existing ones.
        if not experiment and not current_user.is_teacher:
            flash('Students cannot create new experiments.', 'danger')
            return redirect(url_for('journals.view', id=journal_id))

        try:
            # Validate input — resolve checkbox booleans first so that
            # unchecked toggles become False (not the schema default True).
            form_data = _resolve_checkboxes(request.form.to_dict())
            data = ExperimentSchema(**form_data)
            
            # Collect image files
            images = {
                'theory_image': request.files.get('theory_image'),
                'graph_image': request.files.get('graph_image'),
                'observation_image': request.files.get('observation_image'),
                'observation_image_2': request.files.get('observation_image_2'),
            }
            
            # Get delete flags — match the HTML checkbox names (remove_*) and values (on)
            delete_images = set()
            for img_field in ['theory_image', 'graph_image', 'observation_image', 'observation_image_2']:
                if request.form.get(f'remove_{img_field}') == 'on':
                    delete_images.add(img_field)
            
            # Create or update
            if experiment:
                exp_service.update_experiment(
                    experiment=experiment,
                    data=data,
                    images=images,
                    delete_images=delete_images,
                )
                flash('Experiment updated successfully!', 'success')
            else:
                exp_service.create_experiment(
                    journal_id=journal_id,
                    data=data,
                    images=images,
                )
                flash('Experiment created successfully!', 'success')
            
            return redirect(url_for('journals.view', id=journal_id))
            
        except ValidationError as e:
            for error in e.errors():
                field = error['loc'][0] if error['loc'] else 'form'
                message = error['msg']
                flash(f'{field.capitalize()}: {message}', 'danger')
            return render_template(
                'experiment_form.html',
                journal=journal,
                exp=experiment,
                template_defaults=template_defaults,
                form_data=request.form,
            )

        except Exception:
            # m-12: Log full traceback server-side; show generic message to user.
            from app.core.logging_config import get_logger as _gl
            _gl(__name__).exception('Failed to save experiment')
            flash('Failed to save experiment. Please try again.', 'danger')
    
    return render_template(
        'experiment_form.html',
        journal=journal,
        exp=experiment,
        template_defaults=template_defaults,
    )


@experiments_bp.route('/experiment/<int:id>/copy', methods=['POST'])
@login_required
def copy(id: int):
    """Copy an experiment to another journal."""
    exp_service = get_experiment_service()
    journal_service = JournalService()

    try:
        experiment = exp_service.get_experiment(id)

        # Verify caller can access the SOURCE journal
        if not journal_service.can_access(experiment.journal_id, current_user.id):
            flash('You do not have access to this experiment.', 'danger')
            return redirect(url_for('journals.index'))

        target_journal_id = request.form.get('target_journal_id', type=int)
        if not target_journal_id:
            flash('A destination journal is required.', 'danger')
            return redirect(_safe_referrer())

        # Verify caller can access the TARGET journal
        if not journal_service.can_access(target_journal_id, current_user.id):
            flash('You do not have access to the destination journal.', 'danger')
            return redirect(_safe_referrer())

        exp_service.copy_experiment(id, target_journal_id)
        flash('Experiment copied successfully.', 'success')
        return redirect(url_for('journals.view', id=target_journal_id))

    except Exception:
        # m-12: Log full traceback; show generic message to user.
        from app.core.logging_config import get_logger as _gl
        _gl(__name__).exception('Failed to copy experiment id=%s', id)
        flash('Failed to copy experiment. Please try again.', 'danger')
        return redirect(_safe_referrer())


@experiments_bp.route('/experiment/<int:id>/delete', methods=['POST'])
@login_required
def delete(id: int):
    """Delete experiment."""
    exp_service = get_experiment_service()
    journal_service = JournalService()

    # RBAC: only teachers and admins can delete experiments
    if not current_user.is_teacher:
        flash('Students cannot delete experiments.', 'danger')
        return redirect(_safe_referrer())
    
    try:
        experiment = exp_service.get_experiment(id)
        journal_id = experiment.journal_id
        
        # Check journal ownership
        if not journal_service.is_owner(journal_id, current_user.id):
            flash('Only the journal owner can delete experiments.', 'danger')
            return redirect(url_for('journals.view', id=journal_id))
        
        # Delete
        exp_service.delete_experiment(experiment)
        
        flash('Experiment deleted successfully.', 'success')
        return redirect(url_for('journals.view', id=journal_id))
        
    except Exception:
        # m-12: Log full traceback; show generic message to user.
        from app.core.logging_config import get_logger as _gl
        _gl(__name__).exception('Failed to delete experiment id=%s', id)
        flash('Failed to delete experiment. Please try again.', 'danger')
        return redirect(_safe_referrer())