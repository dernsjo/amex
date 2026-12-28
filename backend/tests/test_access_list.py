"""Only listed emails get in once a list is set."""

import pytest

from app import models
from app.settings import Settings, settings
from tests.conftest import make_token


def get_me(client, email, sub="u1"):
    return client.get("/me", headers={"Authorization": f"Bearer {make_token(sub, email)}"})


def test_listed_email_gets_in(anon, monkeypatch):
    monkeypatch.setattr(settings, "allowed_emails", "axel@example.com, Ebba@example.com")
    assert get_me(anon, "Axel@example.com").status_code == 200
    assert get_me(anon, "ebba@example.com", "u2").status_code == 200


def test_unlisted_email_is_403_and_leaves_no_user(anon, db_session, monkeypatch):
    monkeypatch.setattr(settings, "allowed_emails", "axel@example.com")
    assert get_me(anon, "stranger@example.com").status_code == 403
    with db_session() as db:
        assert db.query(models.User).count() == 0


def test_removing_someone_locks_them_out(anon, monkeypatch):
    assert get_me(anon, "ebba@example.com").status_code == 200
    monkeypatch.setattr(settings, "allowed_emails", "axel@example.com")
    assert get_me(anon, "ebba@example.com").status_code == 403


@pytest.mark.parametrize("vercel, allowed", [(False, True), (True, False)])
def test_empty_list_is_open_locally_and_closed_on_vercel(anon, monkeypatch, vercel, allowed):
    monkeypatch.setattr(settings, "allowed_emails", "")
    monkeypatch.setattr(settings, "vercel", vercel)
    assert get_me(anon, "axel@example.com").status_code == (200 if allowed else 403)


@pytest.mark.parametrize("given", ["postgres://u:p@h/db", "postgresql://u:p@h/db", "postgresql+psycopg://u:p@h/db"])
def test_postgres_urls_use_psycopg(given):
    assert Settings(database_url=given).database_url == "postgresql+psycopg://u:p@h/db"


def test_vercel_without_a_database_says_so():
    with pytest.raises(ValueError, match="DATABASE_URL is not set"):
        Settings(vercel=True, database_url="sqlite:///x.db")
    assert Settings(vercel=True, database_url="postgres://u:p@h/db").vercel
