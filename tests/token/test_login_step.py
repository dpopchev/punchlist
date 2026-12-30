"""Tests for the step of the stored login the pull and the push share."""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from punchlist.client import parse_client
from punchlist.http_json import HttpError
from punchlist.text_file import ReadText
from punchlist.token import (
    NO_LOGIN,
    REFUSAL_CAUSES,
    StoredLogin,
    Token,
    read_stored_login,
    renewed_token,
    token_to_text,
)

pytestmark = pytest.mark.command

_CLIENT_PATH = Path("/login/client.json")
_TOKEN_PATH = Path("/login/token.json")
_CLIENT_TEXT = json.dumps(
    {
        "installed": {
            "client_id": "client-1",
            "client_secret": "secret-1",
            "auth_uri": "https://auth.example/auth",
            "token_uri": "https://token.example/token",
        }
    }
)
_STORED = Token("access-1", "refresh-1", 2000.0)
_CLIENT_LINE = (
    "The client file is missing or unusable: /login/client.json. "
    "Run punch login to see how to make one."
)
_REFUSED_LINE = "The login is needed again: Google refused to renew it. Run punch login."


def _files(files: dict[Path, str]) -> ReadText:
    def read_text(path: Path) -> str:
        if path not in files:
            raise FileNotFoundError(path)
        return files[path]

    return read_text


def _read(files: dict[Path, str]) -> tuple[StoredLogin | None, list[str]]:
    lines: list[str] = []
    login = read_stored_login(
        token_path=_TOKEN_PATH,
        client_path=_CLIENT_PATH,
        read_text=_files(files),
        out=lines.append,
    )
    return login, lines


def test_read_stored_login_prints_the_no_login_line_when_the_token_is_missing() -> None:
    assert _read({_CLIENT_PATH: _CLIENT_TEXT}) == (None, [NO_LOGIN])


def test_read_stored_login_prints_the_client_line_when_the_client_file_is_missing() -> None:
    assert _read({_TOKEN_PATH: token_to_text(_STORED)}) == (None, [_CLIENT_LINE])


def test_read_stored_login_returns_the_token_and_the_client_when_both_are_read() -> None:
    files = {_TOKEN_PATH: token_to_text(_STORED), _CLIENT_PATH: _CLIENT_TEXT}
    assert _read(files) == (StoredLogin(_STORED, parse_client(_CLIENT_TEXT)), [])


def test_renewed_token_keeps_an_unexpired_token_without_a_request() -> None:
    posted: list[str] = []

    def post(url: str, form: Mapping[str, str]) -> dict[str, object]:
        posted.append(url)
        return {}

    token = renewed_token(
        StoredLogin(_STORED, parse_client(_CLIENT_TEXT)),
        token_path=_TOKEN_PATH,
        post_form=post,
        write_token=lambda path, text: None,
        remove_token=lambda path: None,
        now=lambda: 1000.0,
        out=lambda line: None,
    )
    assert (token, posted) == (_STORED, [])


def test_renewed_token_prints_the_refusal_lines_when_google_refuses() -> None:
    lines: list[str] = []

    def refuse(url: str, form: Mapping[str, str]) -> dict[str, object]:
        raise HttpError(400, "invalid_grant", error_name="invalid_grant")

    token = renewed_token(
        StoredLogin(_STORED, parse_client(_CLIENT_TEXT)),
        token_path=_TOKEN_PATH,
        post_form=refuse,
        write_token=lambda path, text: None,
        remove_token=lambda path: None,
        now=lambda: 3000.0,
        out=lines.append,
    )
    assert (token, lines) == (None, [_REFUSED_LINE, *REFUSAL_CAUSES])


def test_renewed_token_prints_the_failure_line_when_the_renewal_fails() -> None:
    lines: list[str] = []

    def fail(url: str, form: Mapping[str, str]) -> dict[str, object]:
        raise HttpError(503, "unavailable")

    token = renewed_token(
        StoredLogin(_STORED, parse_client(_CLIENT_TEXT)),
        token_path=_TOKEN_PATH,
        post_form=fail,
        write_token=lambda path, text: None,
        remove_token=lambda path: None,
        now=lambda: 3000.0,
        out=lines.append,
    )
    assert (token, lines) == (None, ["The renewal of the login failed: HTTP 503: unavailable"])
