"""app/__init__.py — Application factory.

Creates and configures the Flask application instance.
"""

from __future__ import annotations

import os
import time
from urllib.parse import urlparse

from flask import Flask, request

from app.core.logging_config import get_logger, setup_logging
from app.extensions import csrf, db, limiter, login_manager
from config import get_config

logger = get_logger(__name__)


def _safe_referrer(req, fallback: str) -> str:
    """Return the Referer URL only when it points to this server.

    Browsers send the Referer as an absolute URL.  We accept it when the
    netloc matches the current request host (same-origin) or when it is a
    plain relative path.  External URLs are silently replaced by *fallback*
    to prevent open-redirect attacks.
    """
    ref = req.referrer
    if ref:
        parsed = urlparse(ref)
        # Relative path — safe
        if not parsed.scheme and not parsed.netloc and parsed.path.startswith('/'):
            return ref
        # Absolute URL from same host — safe
        if parsed.netloc == req.host:
            return ref
    return fallback

# Column migrations applied on startup (table, column, SQL type definition).
_MIGRATIONS: tuple[tuple[str, str, str], ...] = (
    ("experiment", "reaction", "TEXT"),
    ("experiment", "include_reaction", "BOOLEAN DEFAULT 0"),
    ("experiment", "latex_reaction", "BOOLEAN DEFAULT 0"),
    ("experiment", "latex_procedure", "BOOLEAN DEFAULT 0"),
    ("user", "email", "TEXT"),
    ("user", "role", "TEXT NOT NULL DEFAULT 'teacher'"),
    ("journal", "template_id", "INTEGER REFERENCES journal_template(id) ON DELETE SET NULL"),
    # Formulation section
    ("experiment", "formulation", "TEXT"),
    ("experiment", "formulation_tables_json", "TEXT"),
    ("experiment", "include_formulation", "BOOLEAN DEFAULT 1"),
    ("experiment", "latex_formulation", "BOOLEAN DEFAULT 0"),
    ("journal_template", "include_formulation", "BOOLEAN DEFAULT 1"),
    # Image captions and second observation image
    ("experiment", "theory_image_caption", "TEXT"),
    ("experiment", "graph_image_caption", "TEXT"),
    ("experiment", "observation_image_caption", "TEXT"),
    ("experiment", "observation_image_2", "TEXT"),
    ("experiment", "observation_image_2_caption", "TEXT"),
    # Section toggles added after initial schema
    ("experiment", "include_graph", "BOOLEAN DEFAULT 1"),
    ("experiment", "include_result", "BOOLEAN DEFAULT 1"),
    ("experiment", "include_requirements", "BOOLEAN DEFAULT 1"),
    ("experiment", "include_procedure", "BOOLEAN DEFAULT 1"),
    ("experiment", "include_data_tables", "BOOLEAN DEFAULT 1"),
    # LaTeX-mode toggles
    ("experiment", "latex_theory", "BOOLEAN DEFAULT 0"),
    ("experiment", "latex_observation", "BOOLEAN DEFAULT 0"),
    ("experiment", "latex_result", "BOOLEAN DEFAULT 0"),
    ("experiment", "latex_tables", "BOOLEAN DEFAULT 0"),
    ("experiment", "latex_requirements", "BOOLEAN DEFAULT 0"),
    ("experiment", "latex_calculation", "BOOLEAN DEFAULT 0"),
)


def create_app(config_name: str | None = None) -> Flask:
    """Application factory.

    Args:
        config_name: Configuration name (``'development'``, ``'production'``,
            ``'testing'``).  Defaults to the ``APP_ENV`` env-var or
            ``'development'``.

    Returns:
        Fully configured Flask application.
    """
    setup_logging()
    logger.info("Application starting...")

    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    app = Flask(
        __name__,
        instance_relative_config=False,
        template_folder=os.path.join(project_root, "templates"),
        static_folder=os.path.join(project_root, "static"),
    )

    if config_name is None:
        config_name = os.environ.get("APP_ENV", "development")

    app.config.from_object(get_config(config_name))

    # Runtime folders
    app.config["UPLOAD_FOLDER"] = os.path.join(project_root, "static", "uploads")
    app.config["OUTPUT_FOLDER"] = os.path.join(project_root, "outputs")
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["OUTPUT_FOLDER"], exist_ok=True)

    # Extensions
    db.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to access this page."
    login_manager.login_message_category = "warning"

    register_blueprints(app)

    @app.route("/health")
    def health():  # noqa: ANN202
        from flask import jsonify
        from sqlalchemy import text as sql_text
        try:
            db.session.execute(sql_text("SELECT 1"))
            db_ok = True
        except Exception as exc:
            logger.error("Health check: DB unreachable", extra={"error": str(exc)})
            db_ok = False
        status = "ok" if db_ok else "degraded"
        return jsonify({"status": status, "db": db_ok}), (200 if db_ok else 503)

    register_error_handlers(app)
    _register_request_logging(app)

    with app.app_context():
        from app import models  # noqa: F401 — register ORM models
        db.create_all()
        _migrate_db()

    return app


def _migrate_db() -> None:
    """Add missing columns to existing tables (safe, idempotent)."""
    from sqlalchemy import inspect, text

    # C-05: The table/column values must come exclusively from the hardcoded
    # _MIGRATIONS tuple. Assert this defensively so that if the tuple source
    # ever changes (e.g. loaded from a config file) raw SQL injection cannot
    # occur.
    _allowed_tables = {entry[0] for entry in _MIGRATIONS}
    _allowed_columns = {entry[1] for entry in _MIGRATIONS}

    inspector = inspect(db.engine)

    for table, col, col_def in _MIGRATIONS:
        # C-05: Guard: only proceed if both names are from our known set.
        if table not in _allowed_tables or col not in _allowed_columns:
            raise RuntimeError(
                f"Migration rejected: unknown table/column '{table}.{col}'"
            )
        try:
            existing = {c["name"] for c in inspector.get_columns(table)}
            if col not in existing:
                with db.engine.connect() as conn:
                    conn.execute(
                        text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")
                    )
                    conn.commit()
        except Exception as exc:
            logger.error(
                "DB migration step failed — aborting startup",
                extra={"table": table, "column": col, "error": str(exc)},
            )
            raise RuntimeError(
                f"Migration failed for {table}.{col}: {exc}"
            ) from exc


def register_blueprints(app: Flask) -> None:
    """Register Flask blueprints."""
    from app.routes import admin_bp, api_bp, auth_bp, csv_bp, experiments_bp, journals_bp, pdf_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(journals_bp)
    app.register_blueprint(experiments_bp)
    app.register_blueprint(pdf_bp)
    app.register_blueprint(csv_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(admin_bp)

    # ── CLI command: flask set-admin <username> ──────────────────────
    import click

    @app.cli.command("set-admin")
    @click.argument("username")
    def set_admin(username: str) -> None:  # noqa: ANN202
        """Promote USERNAME to the admin role."""
        from app.models.user import User
        user = User.query.filter_by(username=username.lower()).first()
        if not user:
            click.echo(f"Error: user '{username}' not found.", err=True)
            raise SystemExit(1)
        user.role = "admin"
        db.session.commit()
        click.echo(f"✓ '{username}' is now an admin.")

    # ── CLI command: flask downgrade-students ─────────────────────────────────
    @app.cli.command("downgrade-students")
    def downgrade_students():
        """Set all non-admin users to the student role."""
        from app.models.user import User
        from app.extensions import db
        # C-01: Removed hardcoded 'hdd' username exemption.
        # Only admins are protected (by the role filter below).
        users = User.query.filter(User.role == 'teacher').all()
        count = 0
        for u in users:
            u.role = 'student'
            count += 1
        db.session.commit()
        click.echo(f"Downgraded {count} users to student role.")
    # M-09: @app.cli.command already registers the command; no add_command needed.


def register_error_handlers(app: Flask) -> None:
    """Register error handlers."""
    from flask import flash, jsonify, redirect, request, url_for

    @app.errorhandler(404)
    def not_found(error):  # noqa: ANN001, ANN202
        flash("Page not found.", "warning")
        return redirect(url_for("journals.index"))

    @app.errorhandler(403)
    def forbidden(error):  # noqa: ANN001, ANN202
        flash("Access forbidden.", "danger")
        return redirect(url_for("journals.index"))

    @app.errorhandler(413)
    def request_entity_too_large(error):  # noqa: ANN001, ANN202
        flash("File too large. Maximum size is 10 MB.", "danger")
        return redirect(_safe_referrer(request, url_for("journals.index")))

    @app.errorhandler(500)
    def internal_error(error):  # noqa: ANN001, ANN202
        db.session.rollback()
        flash("An internal error occurred.", "danger")
        return redirect(url_for("journals.index"))

    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):  # noqa: ANN001, ANN202
        if request.is_json or request.path.startswith("/api/"):
            return jsonify({
                "status": "error",
                "message": "CSRF token missing or invalid. Refresh the page and try again.",
            }), 400
        flash("Your session expired or the request was invalid. Please try again.", "danger")
        return redirect(_safe_referrer(request, url_for("journals.index")))


def _register_request_logging(app: Flask) -> None:
    """Register before/after request hooks for HTTP request logging."""
    req_logger = get_logger(__name__)

    @app.before_request
    def start_timer() -> None:
        request.start_time = time.time()

    @app.after_request
    def log_request(response):  # noqa: ANN001, ANN202
        start_time = getattr(request, "start_time", time.time())
        duration = time.time() - start_time
        req_logger.info(
            "HTTP Request",
            extra={
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_sec": round(duration, 3),
            },
        )
        return response

    @app.teardown_request
    def log_exception(exception=None):
        if exception:
            start_time = getattr(request, 'start_time', time.time())
            duration = time.time() - start_time
            logger.error(
                "Unhandled exception",
                extra={
                    "method": request.method,
                    "path": request.path,
                    "duration_sec": round(duration, 3),
                    "error": str(exception),
                }
            )