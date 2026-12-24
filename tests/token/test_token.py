"""Tests for gtasks.token -- the credential Google issues, its text form and its private write."""

import os
import stat
from pathlib import Path

import pytest

from punchlist.token import (
    Token,
    TokenError,
    refreshed_token,
    remove_token,
    token_from_response,
    token_from_text,
    token_is_expired,
    token_to_text,
    write_token,
)


@pytest.mark.model
def test_token_is_expired_once_now_reaches_expires_at() -> None:
    assert token_is_expired(Token("a", "r", 100.0), 100.0)


@pytest.mark.model
def test_token_is_expired_is_false_before_expires_at() -> None:
    assert not token_is_expired(Token("a", "r", 100.0), 99.9)


@pytest.mark.model
def test_refreshed_token_holds_the_new_access_part_and_expiry() -> None:
    body = {"access_token": "b", "expires_in": 60}
    assert refreshed_token(Token("a", "r", 1.0), body, 1000.0) == Token("b", "r", 1060.0)


@pytest.mark.model
def test_refreshed_token_takes_a_refresh_part_the_answer_carries() -> None:
    body = {"access_token": "b", "refresh_token": "r2", "expires_in": 60}
    assert refreshed_token(Token("a", "r", 1.0), body, 0.0).refresh_token == "r2"


@pytest.mark.model
def test_refreshed_token_refuses_an_answer_with_no_access_part() -> None:
    with pytest.raises(TokenError):
        refreshed_token(Token("a", "r", 1.0), {"expires_in": 60}, 0.0)


@pytest.mark.model
def test_refreshed_token_refuses_an_answer_with_no_lifetime() -> None:
    with pytest.raises(TokenError):
        refreshed_token(Token("a", "r", 1.0), {"access_token": "b"}, 0.0)


@pytest.mark.edge
def test_remove_token_removes_the_file(tmp_path: Path) -> None:
    path = tmp_path / "token.json"
    path.write_text("text", encoding="utf-8")
    remove_token(path)
    assert not path.exists()


@pytest.mark.edge
def test_remove_token_accepts_a_missing_file(tmp_path: Path) -> None:
    remove_token(tmp_path / "token.json")
    assert not (tmp_path / "token.json").exists()


@pytest.mark.model
def test_a_response_becomes_a_token_expiring_at_now_plus_expires_in() -> None:
    body = {"access_token": "a", "refresh_token": "r", "expires_in": 3600}
    assert token_from_response(body, 1000.0) == Token("a", "r", 4600.0)


@pytest.mark.model
def test_a_response_with_no_access_token_is_refused() -> None:
    with pytest.raises(TokenError):
        token_from_response({"refresh_token": "r", "expires_in": 1}, 0.0)


@pytest.mark.model
def test_a_response_with_no_refresh_token_is_refused() -> None:
    with pytest.raises(TokenError):
        token_from_response({"access_token": "a", "expires_in": 1}, 0.0)


@pytest.mark.model
def test_the_text_form_round_trips() -> None:
    token = Token("a", "r", 12.5)
    assert token_from_text(token_to_text(token)) == token


@pytest.mark.model
def test_text_that_is_no_token_is_refused() -> None:
    with pytest.raises(TokenError):
        token_from_text('{"access_token": "a"}')


@pytest.mark.edge
def test_write_token_makes_the_file_private(tmp_path: Path) -> None:
    path = tmp_path / "state" / "punchlist" / "token.json"
    write_token(path, "text")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.edge
def test_write_token_keeps_the_text(tmp_path: Path) -> None:
    path = tmp_path / "token.json"
    write_token(path, "text")
    assert path.read_text(encoding="utf-8") == "text"


@pytest.mark.edge
def test_write_token_replaces_an_existing_file_with_mode_0600(tmp_path: Path) -> None:
    path = tmp_path / "token.json"
    path.write_text("old", encoding="utf-8")
    os.chmod(path, 0o644)
    write_token(path, "new")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
