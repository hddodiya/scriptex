"""
tests/conftest.py — Shared pytest fixtures.

Provides:
  - app        : Flask test application (testing config, in-memory SQLite)
                 Recreated per test function to guarantee an empty database.
  - db_session : The db.session bound to the current app context.
  - client     : Flask test client (unauthenticated)
  - auth_client: test client with a logged-in user
  - user       : a persisted User instance
  - subject    : a fully-resolved Program → Semester → Subject hierarchy
"""

import pytest
from app import create_app
from app.extensions import db as _db


# ── Application & DB fixtures ───────────────────────────────────────────────

@pytest.fixture()
def app():
    """
    Create a fresh Flask app with an empty in-memory SQLite database for
    every test function.  Tables are dropped automatically on teardown.
    """
    flask_app = create_app('testing')
    flask_app.config.update({
        'TESTING': True,
        'WTF_CSRF_ENABLED': False,
        'SERVER_NAME': 'localhost',
    })
    with flask_app.app_context():
        _db.create_all()
        yield flask_app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def db_session(app):
    """Return the SQLAlchemy session for the current test's app context."""
    return _db.session


# ── HTTP client fixtures ────────────────────────────────────────────────────

@pytest.fixture()
def client(app):
    """Unauthenticated Flask test client."""
    return app.test_client()


@pytest.fixture()
def user(app, db_session):
    """
    A registered user committed to the test database.

    Returns a ``User`` ORM instance with ``username='testuser'`` and
    ``password='Password1!'``.
    """
    from app.models import User

    u = User(username='testuser')
    u.set_password('Password1!')
    db_session.add(u)
    db_session.commit()
    return u


@pytest.fixture()
def auth_client(app, user):
    """Test client with *user* already logged in via Flask-Login session."""
    c = app.test_client()
    with c.session_transaction() as sess:
        sess['_user_id'] = str(user.id)
        sess['_fresh'] = True
    return c


# ── Academic fixtures ───────────────────────────────────────────────────────

@pytest.fixture()
def subject(app, db_session):
    """A minimal Program → Semester → Subject hierarchy for journal tests."""
    from app.models.academic import Program, Semester, Subject

    prog = Program(name='Test Program')
    db_session.add(prog)
    db_session.flush()

    sem = Semester(number=1, program_id=prog.id)
    db_session.add(sem)
    db_session.flush()

    subj = Subject(name='Test Subject', code='TS101', semester_id=sem.id)
    db_session.add(subj)
    db_session.commit()
    return subj
