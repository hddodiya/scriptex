"""
tests/unit/test_auth_service.py — Unit tests for AuthService.

Repositories are mocked; no database required.
"""

from unittest.mock import MagicMock
import pytest

from app.services.auth_service import AuthService
from app.schemas.auth import RegisterSchema, LoginSchema
from app.core.exceptions import ResourceConflictError, AuthenticationError


# ── Helpers ─────────────────────────────────────────────────────────────────

def _make_service(user_repo=None):
    repo = user_repo or MagicMock()
    return AuthService(user_repo=repo), repo


def _reg_schema(username='alice', password='Password1!', confirm='Password1!'):
    return RegisterSchema(
        username=username,
        password=password,
        confirm_password=confirm,
    )


def _login_schema(username='alice', password='Password1!'):
    return LoginSchema(username=username, password=password)


# ── register ─────────────────────────────────────────────────────────────────

class TestRegister:
    def test_creates_user_when_username_available(self):
        svc, repo = _make_service()
        repo.username_exists.return_value = False
        mock_user = MagicMock()
        repo.create_user.return_value = mock_user

        result = svc.register(_reg_schema())

        repo.create_user.assert_called_once_with('alice', 'Password1!')
        repo.commit.assert_called_once()
        assert result is mock_user

    def test_raises_conflict_when_username_taken(self):
        svc, repo = _make_service()
        repo.username_exists.return_value = True

        with pytest.raises(ResourceConflictError):
            svc.register(_reg_schema())

        repo.create_user.assert_not_called()

    def test_username_normalised_before_check(self):
        svc, repo = _make_service()
        repo.username_exists.return_value = False
        repo.create_user.return_value = MagicMock()

        svc.register(_reg_schema(username='ALICE'))

        # RegisterSchema normalises to lowercase before AuthService sees it.
        repo.username_exists.assert_called_once_with('alice')


# ── login ─────────────────────────────────────────────────────────────────────

class TestLogin:
    def test_returns_user_on_valid_credentials(self):
        svc, repo = _make_service()
        mock_user = MagicMock()
        repo.authenticate.return_value = mock_user

        result = svc.login(_login_schema())

        assert result is mock_user

    def test_raises_authentication_error_on_bad_credentials(self):
        svc, repo = _make_service()
        repo.authenticate.return_value = None

        with pytest.raises(AuthenticationError):
            svc.login(_login_schema())
