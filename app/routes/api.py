"""
app/routes/api.py — JSON API routes.

Handles AJAX requests for dynamic UI elements
(cascading dropdowns, etc.).
"""

from flask import Blueprint, jsonify, request
from flask_login import login_required
from pydantic import ValidationError

from app.services import AcademicService
from app.schemas import ProgramSchema, SemesterSchema, SubjectSchema

api_bp = Blueprint('api', __name__)


# ── Programs ──────────────────────────────────────────────────────────────

@api_bp.route('/programs', methods=['GET'])
@login_required
def list_programs():
    """List all programs."""
    academic_service = AcademicService()
    programs = academic_service.list_programs()
    return jsonify([
        {'id': p.id, 'name': p.name}
        for p in programs
    ])


@api_bp.route('/programs', methods=['POST'])
@login_required
def create_program():
    """Create or get program."""
    try:
        academic_service = AcademicService()
        data = ProgramSchema(**(request.get_json(silent=True) or {}))
        program, created = academic_service.get_or_create_program(data.name)
        
        return jsonify({
            'id': program.id,
            'name': program.name,
            'created': created,
        })
        
    except ValidationError as e:
        return jsonify({'error': e.errors()}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 400


# ── Semesters ─────────────────────────────────────────────────────────────

@api_bp.route('/programs/<int:program_id>/semesters', methods=['GET'])
@login_required
def list_semesters(program_id: int):
    """List semesters for program."""
    academic_service = AcademicService()
    semesters = academic_service.list_semesters(program_id)
    return jsonify([
        {'id': s.id, 'number': s.number}
        for s in semesters
    ])


@api_bp.route('/semesters', methods=['POST'])
@login_required
def create_semester():
    """Create or get semester."""
    try:
        academic_service = AcademicService()
        data = SemesterSchema(**(request.get_json(silent=True) or {}))
        semester, created = academic_service.get_or_create_semester(
            data.program_id,
            data.number,
        )
        
        return jsonify({
            'id': semester.id,
            'number': semester.number,
            'program_id': semester.program_id,
            'created': created,
        })
        
    except ValidationError as e:
        return jsonify({'error': e.errors()}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 400


# ── Subjects ──────────────────────────────────────────────────────────────

@api_bp.route('/semesters/<int:semester_id>/subjects', methods=['GET'])
@login_required
def list_subjects(semester_id: int):
    """List subjects for semester."""
    academic_service = AcademicService()
    subjects = academic_service.list_subjects(semester_id)
    return jsonify([
        {'id': s.id, 'name': s.name, 'code': s.code}
        for s in subjects
    ])


@api_bp.route('/subjects', methods=['POST'])
@login_required
def create_subject():
    """Create or get subject."""
    try:
        academic_service = AcademicService()
        data = SubjectSchema(**(request.get_json(silent=True) or {}))
        subject, created = academic_service.get_or_create_subject(
            data.semester_id,
            data.name,
            data.code,
        )
        
        return jsonify({
            'id': subject.id,
            'name': subject.name,
            'code': subject.code,
            'semester_id': subject.semester_id,
            'created': created,
        })
        
    except ValidationError as e:
        return jsonify({'error': e.errors()}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 400