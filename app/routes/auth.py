"""app/routes/auth.py — Authentication routes.

Handles user registration, login, and logout.
Uses AuthService for business logic.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from pydantic import ValidationError
from urllib.parse import urlparse
from werkzeug.wrappers import Response as WerkzeugResponse

from app.services import AuthService
from app.schemas import RegisterSchema, LoginSchema
from app.core import AuthenticationError, ResourceConflictError
from app.extensions import limiter

auth_bp = Blueprint('auth', __name__)


# NOTE: AuthService is instantiated inside each view function (not at module
# level) to stay within the Flask application context and avoid stale
# SQLAlchemy session state across requests.


@auth_bp.route('/register', methods=['GET', 'POST'])
@limiter.limit('10 per minute')
def register():
    """User registration."""
    if current_user.is_authenticated:
        return redirect(url_for('journals.index'))
    
    if request.method == 'POST':
        try:
            # Validate input
            data = RegisterSchema(**request.form.to_dict())

            # ── Domain whitelist (m-05: exact domain match, not endswith) ─────
            allowed_domain = current_app.config.get('ALLOWED_EMAIL_DOMAIN', '').lstrip('@')
            if allowed_domain:
                email_domain = data.email.split('@')[-1].lower()
                if email_domain != allowed_domain.lower():
                    flash(
                        f'Registration is restricted to @{allowed_domain} email addresses.',
                        'danger',
                    )
                    return render_template('auth_register.html')

            # ── Role derivation ───────────────────────────────────────────────
            cfg_code = current_app.config.get('TEACHER_REG_CODE', '')
            if not cfg_code:
                # No code configured — all registrations are teachers (backwards-compatible)
                role = 'teacher'
            elif data.teacher_code and data.teacher_code == cfg_code:
                role = 'teacher'
            else:
                role = 'student'

            # Register user
            auth_service = AuthService()
            user = auth_service.register(data, role=role)

            # C-02: Clear pre-login session to prevent session fixation.
            session.clear()
            login_user(user)
            flash(f'Welcome, {user.username}! Your account has been created.', 'success')
            return redirect(url_for('journals.index'))
            
        except ValidationError as e:
            # Pydantic validation errors
            for error in e.errors():
                field = error['loc'][0] if error['loc'] else 'form'
                message = error['msg']
                flash(f'{field.capitalize()}: {message}', 'danger')
        
        except ResourceConflictError as e:
            flash(str(e), 'danger')
        
        except Exception as e:
            current_app.logger.exception('Registration error')
            flash('Registration failed due to an internal error. Please try again.', 'danger')
    
    return render_template('auth_register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit('10 per minute')
def login():
    """User login."""
    if current_user.is_authenticated:
        return redirect(url_for('journals.index'))
    
    if request.method == 'POST':
        try:
            # Validate input
            data = LoginSchema(**request.form.to_dict())
            
            # Authenticate
            auth_service = AuthService()
            user = auth_service.login(data)
            
            # C-02: Clear pre-login session to prevent session fixation.
            remember = request.form.get('remember') == 'on'
            session.clear()
            login_user(user, remember=remember)
            
            # Redirect to next page or home
            next_page = request.args.get('next')
            # Reject anything that isn't a plain relative path.
            # ///attacker.com has an empty netloc in urlparse but modern
            # browsers treat it as a protocol-relative redirect, so we
            # additionally block anything that starts with '//'.
            if next_page and (
                not next_page.startswith('/')
                or next_page.startswith('//')
            ):
                next_page = None
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(next_page or url_for('journals.index'))
            
        except ValidationError as e:
            for error in e.errors():
                field = error['loc'][0] if error['loc'] else 'form'
                message = error['msg']
                flash(f'{field.capitalize()}: {message}', 'danger')
        
        except AuthenticationError as e:
            flash(str(e), 'danger')
        
        except Exception as e:
            current_app.logger.exception('Login error')
            flash('Login failed due to an internal error. Please try again.', 'danger')
    
    return render_template('auth_login.html')


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    """User logout. POST-only with CSRF protection (C-03)."""
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('auth.login'))