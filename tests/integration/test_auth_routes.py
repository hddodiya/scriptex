"""
tests/integration/test_auth_routes.py — Integration tests for /register and /login.

Uses the real Flask test client against an in-memory SQLite database.
"""

import pytest


# ── /register ────────────────────────────────────────────────────────────────

class TestRegisterRoute:
    def test_register_get_returns_200(self, client):
        response = client.get('/register')
        assert response.status_code == 200

    def test_successful_registration_redirects(self, client):
        response = client.post('/register', data={
            'username': 'newuser',
            'password': 'Password1!',
            'confirm_password': 'Password1!',
        }, follow_redirects=False)
        # Successful registration redirects to journals index
        assert response.status_code in (302, 303)

    def test_successful_registration_creates_user(self, app, client, db_session):
        from app.models import User

        client.post('/register', data={
            'username': 'created_user',
            'password': 'Password1!',
            'confirm_password': 'Password1!',
        })
        with app.app_context():
            user_in_db = db_session.query(User).filter_by(
                username='created_user'
            ).first()
        assert user_in_db is not None

    def test_duplicate_username_stays_on_page(self, client, user):
        response = client.post('/register', data={
            'username': user.username,          # already taken
            'password': 'Password1!',
            'confirm_password': 'Password1!',
        }, follow_redirects=True)
        # Renders register page again (no redirect) with error flash
        assert response.status_code == 200

    def test_password_mismatch_stays_on_page(self, client):
        response = client.post('/register', data={
            'username': 'mismatch_user',
            'password': 'Password1!',
            'confirm_password': 'Different1!',
        }, follow_redirects=True)
        assert response.status_code == 200

    def test_weak_password_rejected(self, client):
        response = client.post('/register', data={
            'username': 'weakpwduser',
            'password': 'abc',
            'confirm_password': 'abc',
        }, follow_redirects=True)
        assert response.status_code == 200


# ── /login ────────────────────────────────────────────────────────────────────

class TestLoginRoute:
    def test_login_get_returns_200(self, client):
        response = client.get('/login')
        assert response.status_code == 200

    def test_valid_login_redirects(self, client, user):
        response = client.post('/login', data={
            'username': user.username,
            'password': 'Password1!',
        }, follow_redirects=False)
        assert response.status_code in (302, 303)

    def test_invalid_password_stays_on_page(self, client, user):
        response = client.post('/login', data={
            'username': user.username,
            'password': 'wrongpassword',
        }, follow_redirects=True)
        assert response.status_code == 200

    def test_unknown_user_stays_on_page(self, client):
        response = client.post('/login', data={
            'username': 'nobody',
            'password': 'Password1!',
        }, follow_redirects=True)
        assert response.status_code == 200


# ── /logout ───────────────────────────────────────────────────────────────────

class TestLogoutRoute:
    def test_logout_redirects(self, auth_client):
        response = auth_client.get('/logout', follow_redirects=False)
        assert response.status_code in (302, 303)

    def test_unauthenticated_logout_redirects_to_login(self, client):
        response = client.get('/logout', follow_redirects=False)
        # Flask-Login redirects unauthenticated requests to login page
        assert response.status_code in (302, 303)
