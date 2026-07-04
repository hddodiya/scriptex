"""app/routes/admin.py — Admin-only routes.

Handles journal template management.
Only users with role='admin' may access these routes.
"""

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash
)
from flask_login import login_required, current_user
from pydantic import ValidationError

from app.services.journal_template_service import JournalTemplateService
from app.schemas.journal_template import JournalTemplateSchema
from app.core import ResourceNotFoundError, ResourceConflictError

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def _require_admin():
    """Return a redirect response if the current user is not an admin, else None."""
    if not current_user.is_admin:
        flash('Admin access required.', 'danger')
        return redirect(url_for('journals.index'))
    return None


# ── Template list + create ────────────────────────────────────────────────

@admin_bp.route('/templates', methods=['GET', 'POST'])
@login_required
def templates():
    """List all journal templates and handle creation."""
    guard = _require_admin()
    if guard:
        return guard

    svc = JournalTemplateService()

    if request.method == 'POST':
        try:
            data = JournalTemplateSchema(**request.form.to_dict())
            svc.create_template(data)
            flash('Template created successfully.', 'success')
            return redirect(url_for('admin.templates'))
        except ValidationError as e:
            for err in e.errors():
                flash(f"{err['loc'][0]}: {err['msg']}", 'danger')
        except ResourceConflictError as e:
            flash(str(e), 'danger')
        except Exception as e:
            flash(f'Failed to create template: {str(e)}', 'danger')

    all_templates = svc.list_templates()
    programs = svc.list_programs()

    return render_template(
        'admin_templates.html',
        templates=all_templates,
        programs=programs,
    )


# ── Edit ─────────────────────────────────────────────────────────────────

@admin_bp.route('/templates/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_template(id: int):
    """Edit an existing journal template."""
    guard = _require_admin()
    if guard:
        return guard

    svc = JournalTemplateService()

    try:
        template = svc.get_template(id)
    except ResourceNotFoundError:
        flash('Template not found.', 'danger')
        return redirect(url_for('admin.templates'))

    if request.method == 'POST':
        try:
            data = JournalTemplateSchema(**request.form.to_dict())
            svc.update_template(template, data)
            flash('Template updated successfully.', 'success')
            return redirect(url_for('admin.templates'))
        except ValidationError as e:
            for err in e.errors():
                flash(f"{err['loc'][0]}: {err['msg']}", 'danger')
            programs = svc.list_programs()
            return render_template(
                'admin_templates.html',
                templates=svc.list_templates(),
                programs=programs,
                editing=template,
                form_data=request.form,
            )
        except ResourceConflictError as e:
            flash(str(e), 'danger')
        except Exception as e:
            flash('Failed to update template. Please try again.', 'danger')

    programs = svc.list_programs()
    return render_template(
        'admin_templates.html',
        templates=svc.list_templates(),
        programs=programs,
        editing=template,
    )


# ── Delete ────────────────────────────────────────────────────────────────

@admin_bp.route('/templates/<int:id>/delete', methods=['POST'])
@login_required
def delete_template(id: int):
    """Delete a journal template."""
    guard = _require_admin()
    if guard:
        return guard

    svc = JournalTemplateService()
    try:
        template = svc.get_template(id)
        svc.delete_template(template)
        flash('Template deleted.', 'success')
    except ResourceNotFoundError:
        flash('Template not found.', 'warning')
    except Exception as e:
        flash(f'Failed to delete template: {str(e)}', 'danger')

    return redirect(url_for('admin.templates'))
