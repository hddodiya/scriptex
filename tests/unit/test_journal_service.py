"""
tests/unit/test_journal_service.py — Unit tests for JournalService.

All repositories are replaced with MagicMock objects so these tests run
without a database.
"""

from unittest.mock import MagicMock, patch
import pytest

from app.services.journal_service import JournalService
from app.schemas.journal import CreateJournalSchema
from app.core.exceptions import (
    ResourceConflictError,
    ResourceNotFoundError,
    JournalServiceError,
    AuthorizationError,
)


# ── Helpers ─────────────────────────────────────────────────────────────────

def _make_service(**overrides):
    """Return a JournalService with all repositories mocked."""
    defaults = dict(
        journal_repo=MagicMock(),
        collaborator_repo=MagicMock(),
        program_repo=MagicMock(),
        semester_repo=MagicMock(),
        subject_repo=MagicMock(),
        user_repo=MagicMock(),
        storage=None,
    )
    defaults.update(overrides)
    return JournalService(**defaults)


def _schema(title='Lab 1', subject_id=10):
    """Build a minimal CreateJournalSchema."""
    return CreateJournalSchema(journal_title=title, subject_id=subject_id)


def _mock_subject(subject_id=10):
    """Return a mock Subject with a given id."""
    s = MagicMock()
    s.id = subject_id
    return s


def _mock_journal(journal_id=1, title='Lab 1', subject_id=10, user_id=99):
    """Return a mock Journal."""
    j = MagicMock()
    j.id = journal_id
    j.title = title
    j.subject_id = subject_id
    j.user_id = user_id
    j.logo_image = None
    return j


# ── create_journal ────────────────────────────────────────────────────────────

class TestCreateJournal:
    def test_creates_journal_successfully(self):
        svc = _make_service()
        schema = _schema()
        subject = _mock_subject(subject_id=10)
        journal = _mock_journal()

        svc.subject_repo.get.return_value = subject
        svc.journal_repo.find_by_user_title_subject.return_value = None
        svc.journal_repo.create.return_value = journal

        result = svc.create_journal(user_id=99, data=schema)

        svc.journal_repo.create.assert_called_once_with({
            'title': 'Lab 1',
            'subject_id': 10,
            'user_id': 99,
        })
        svc.journal_repo.commit.assert_called_once()
        assert result is journal

    def test_raises_conflict_on_duplicate(self):
        svc = _make_service()
        schema = _schema()
        subject = _mock_subject()
        existing = _mock_journal()

        svc.subject_repo.get.return_value = subject
        svc.journal_repo.find_by_user_title_subject.return_value = existing

        with pytest.raises(ResourceConflictError):
            svc.create_journal(user_id=99, data=schema)

        svc.journal_repo.create.assert_not_called()

    def test_raises_not_found_for_missing_subject(self):
        svc = _make_service()
        schema = _schema(subject_id=999)

        svc.subject_repo.get.return_value = None

        with pytest.raises(ResourceNotFoundError):
            svc.create_journal(user_id=99, data=schema)

    def test_saves_logo_when_file_provided(self):
        mock_storage = MagicMock()
        mock_storage.save.return_value = 'logo_1.png'
        svc = _make_service(storage=mock_storage)
        schema = _schema()
        subject = _mock_subject()
        journal = _mock_journal()

        svc.subject_repo.get.return_value = subject
        svc.journal_repo.find_by_user_title_subject.return_value = None
        svc.journal_repo.create.return_value = journal

        logo_file = MagicMock()
        svc.create_journal(user_id=99, data=schema, logo_file=logo_file)

        mock_storage.save.assert_called_once()
        assert journal.logo_image == 'logo_1.png'


# ── _resolve_subject (cascading creation) ────────────────────────────────────

class TestResolveSubject:
    def test_uses_existing_subject_id(self):
        svc = _make_service()
        subject = _mock_subject(subject_id=5)
        svc.subject_repo.get.return_value = subject

        schema = _schema(subject_id=5)
        result = svc._resolve_subject(schema)

        assert result == 5
        svc.subject_repo.get.assert_called_once_with(5)

    def test_cascading_creation_raises_when_fields_missing(self):
        svc = _make_service()
        # subject_id = 0 triggers cascading path; missing program_name etc.
        # We simulate by calling _resolve_subject with a partial schema
        schema = CreateJournalSchema.__new__(CreateJournalSchema)
        object.__setattr__(schema, 'subject_id', 0)
        object.__setattr__(schema, 'program_name', None)
        object.__setattr__(schema, 'semester_number', None)
        object.__setattr__(schema, 'subject_name', None)
        object.__setattr__(schema, 'subject_code', None)

        # subject_repo.get not called because subject_id falsy
        with pytest.raises(JournalServiceError):
            svc._resolve_subject(schema)


# ── add_collaborator ──────────────────────────────────────────────────────────

class TestAddCollaborator:
    def test_raises_authorization_error_if_not_owner(self):
        svc = _make_service()
        journal = _mock_journal(user_id=1)

        from app.schemas.journal import AddCollaboratorSchema
        schema = AddCollaboratorSchema(username='alice')

        with pytest.raises(AuthorizationError):
            svc.add_collaborator(journal=journal, data=schema, current_user_id=99)

    def test_raises_not_found_if_user_missing(self):
        svc = _make_service()
        journal = _mock_journal(user_id=1)
        svc.user_repo.find_by_username.return_value = None

        from app.schemas.journal import AddCollaboratorSchema
        schema = AddCollaboratorSchema(username='ghost')

        with pytest.raises(ResourceNotFoundError):
            svc.add_collaborator(journal=journal, data=schema, current_user_id=1)


# ── remove_collaborator ───────────────────────────────────────────────────────

class TestRemoveCollaborator:
    def test_raises_authorization_error_if_not_owner(self):
        svc = _make_service()
        journal = _mock_journal(user_id=1)

        with pytest.raises(AuthorizationError):
            svc.remove_collaborator(journal=journal, user_id=2, current_user_id=99)
