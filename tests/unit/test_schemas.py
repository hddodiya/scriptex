"""
tests/unit/test_schemas.py — Unit tests for Pydantic validation schemas.

No database or Flask app required — schemas are pure Python.
"""

import pytest
from pydantic import ValidationError

from app.schemas.auth import LoginSchema, RegisterSchema
from app.schemas.journal import CreateJournalSchema, AddCollaboratorSchema


# ── LoginSchema ──────────────────────────────────────────────────────────────

class TestLoginSchema:
    def test_valid_login(self):
        data = LoginSchema(username='alice', password='secret')
        assert data.username == 'alice'

    def test_username_normalised_lowercase(self):
        data = LoginSchema(username='ALICE', password='secret')
        assert data.username == 'alice'

    def test_empty_username_rejected(self):
        with pytest.raises(ValidationError):
            LoginSchema(username='', password='secret')

    def test_empty_password_rejected(self):
        with pytest.raises(ValidationError):
            LoginSchema(username='alice', password='')


# ── RegisterSchema ───────────────────────────────────────────────────────────

class TestRegisterSchema:
    def test_valid_registration(self):
        data = RegisterSchema(
            username='alice',
            password='Password1!',
            confirm_password='Password1!',
        )
        assert data.username == 'alice'

    def test_username_too_short_rejected(self):
        with pytest.raises(ValidationError):
            RegisterSchema(
                username='ab',
                password='Password1!',
                confirm_password='Password1!',
            )

    def test_password_mismatch_rejected(self):
        with pytest.raises(ValidationError):
            RegisterSchema(
                username='alice',
                password='Password1!',
                confirm_password='Different1!',
            )

    def test_weak_password_rejected(self):
        with pytest.raises(ValidationError):
            RegisterSchema(
                username='alice',
                password='abc',
                confirm_password='abc',
            )


# ── CreateJournalSchema ──────────────────────────────────────────────────────

class TestCreateJournalSchema:
    def test_valid_creation(self):
        data = CreateJournalSchema(journal_title='Lab Journal', subject_id=1)
        assert data.title == 'Lab Journal'
        assert data.subject_id == 1

    def test_title_stripped(self):
        data = CreateJournalSchema(journal_title='  Lab  ', subject_id=1)
        assert data.title == 'Lab'

    def test_blank_title_rejected(self):
        with pytest.raises(ValidationError):
            CreateJournalSchema(journal_title='   ', subject_id=1)

    def test_subject_id_must_be_positive(self):
        with pytest.raises(ValidationError):
            CreateJournalSchema(journal_title='Lab', subject_id=0)

    def test_optional_fields_default_to_none(self):
        data = CreateJournalSchema(journal_title='Lab', subject_id=1)
        assert data.program_name is None
        assert data.subject_code is None


# ── AddCollaboratorSchema ────────────────────────────────────────────────────

class TestAddCollaboratorSchema:
    def test_valid_username(self):
        data = AddCollaboratorSchema(username='bob')
        assert data.username == 'bob'

    def test_username_normalized(self):
        data = AddCollaboratorSchema(username='  BOB  ')
        assert data.username == 'bob'

    def test_too_short_rejected(self):
        with pytest.raises(ValidationError):
            AddCollaboratorSchema(username='ab')
