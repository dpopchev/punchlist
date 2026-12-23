"""Tests for gtasks.token -- the credential Google issues, its text form and its private write."""

import os
import stat
from pathlib import Path

import pytest

from gtasks.token import (
    Token,
    TokenError,
    token_from_response,
    token_from_text,
    token_to_text,
    write_token,
)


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
    path = tmp_path / "state" / "gtasks" / "token.json"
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
