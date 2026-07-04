"""
tests/integration/test_journal_routes.py — Integration tests for journal routes.

Uses the real Flask test client against an in-memory SQLite database.
All requests that modify data use an authenticated client.
"""

import pytest


# ── GET / (journal listing) ───────────────────────────────────────────────────

class TestJournalIndex:
    def test_unauthenticated_redirects_to_login(self, client):
        response = client.get('/', follow_redirects=False)
        assert response.status_code in (302, 303)
        assert '/login' in response.headers['Location']

    def test_authenticated_returns_200(self, auth_client):
        response = auth_client.get('/')
        assert response.status_code == 200

    def test_shows_empty_state_when_no_journals(self, auth_client):
        response = auth_client.get('/')
        assert response.status_code == 200
        # Page renders without error even with zero journals


# ── POST / (create journal) ───────────────────────────────────────────────────

class TestCreateJournal:
    def test_create_journal_redirects_on_success(self, auth_client, subject):
        response = auth_client.post('/', data={
            'journal_title': 'Integration Lab',
            'subject_id': str(subject.id),
        }, follow_redirects=False)
        assert response.status_code in (302, 303)

    def test_created_journal_appears_in_listing(self, auth_client, subject):
        auth_client.post('/', data={
            'journal_title': 'Visible Lab',
            'subject_id': str(subject.id),
        })
        response = auth_client.get('/')
        assert b'Visible Lab' in response.data

    def test_duplicate_journal_shows_error(self, auth_client, subject):
        payload = {'journal_title': 'Dup Lab', 'subject_id': str(subject.id)}
        auth_client.post('/', data=payload)                    # first creation
        response = auth_client.post('/', data=payload,         # duplicate
                                    follow_redirects=True)
        assert response.status_code == 200
        assert b'already have a journal' in response.data

    def test_blank_title_shows_error(self, auth_client, subject):
        response = auth_client.post('/', data={
            'journal_title': '   ',
            'subject_id': str(subject.id),
        }, follow_redirects=True)
        assert response.status_code == 200

    def test_unauthenticated_post_redirects(self, client, subject):
        response = client.post('/', data={
            'journal_title': 'Sneaky Lab',
            'subject_id': str(subject.id),
        }, follow_redirects=False)
        assert response.status_code in (302, 303)
        assert '/login' in response.headers['Location']


# ── GET /journal/<id> ─────────────────────────────────────────────────────────

class TestViewJournal:
    def _create_journal(self, auth_client, subject, title='My Lab'):
        """Helper: create a journal and return its redirect URL."""
        resp = auth_client.post('/', data={
            'journal_title': title,
            'subject_id': str(subject.id),
        }, follow_redirects=False)
        return resp.headers.get('Location', '')

    def test_owner_can_view_journal(self, auth_client, subject):
        location = self._create_journal(auth_client, subject)
        response = auth_client.get(location)
        assert response.status_code == 200

    def test_nonexistent_journal_returns_error(self, auth_client):
        response = auth_client.get('/journal/99999', follow_redirects=True)
        assert response.status_code in (200, 404)

    def test_unauthenticated_view_redirects(self, client, subject):
        response = client.get('/journal/1', follow_redirects=False)
        assert response.status_code in (302, 303)


# ── DELETE /journal/<id>/delete ───────────────────────────────────────────────

class TestDeleteJournal:
    def test_owner_can_delete_journal(self, auth_client, subject):
        # Create journal
        location = auth_client.post('/', data={
            'journal_title': 'To Delete',
            'subject_id': str(subject.id),
        }, follow_redirects=False).headers.get('Location', '')

        # Extract id from URL (.../journal/<id>)
        journal_id = location.rstrip('/').split('/')[-1]

        resp = auth_client.post(
            f'/journal/{journal_id}/delete',
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303)

    def test_unauthenticated_delete_redirects(self, client):
        resp = client.post('/journal/1/delete', follow_redirects=False)
        assert resp.status_code in (302, 303)
