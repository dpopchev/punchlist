"""Tests for the renewal of the token -- a refusal is decided by the error the answer names, never
by a word found in its text: an answer that names invalid_grant with status 400 is the refusal,
and an answer that names another error is a failed renewal with its cause, which keeps the token."""

from collections.abc import Mapping
from pathlib import Path

import pytest

from punchlist.client import Client
from punchlist.http_json import HttpError
from punchlist.token import RenewalError, RenewalRefusedError, Token, valid_token

pytestmark = pytest.mark.command

_CLIENT = Client("id-1", "secret-1", "https://accounts.example/auth", "https://oauth.example/token")
_PATH = Path("token.json")
_NOW = 1000.0
_EXPIRED = Token("access-0", "refresh-1", _NOW - 1)
_OTHER_TEXT = (
    '{"error": "invalid_client", "error_description": "The client is not known; '
    'invalid_grant is named in this text only."}'
)


class _Effects:
    """The fakes of the effects: the token endpoint refuses with the error given, and what was
    removed is kept."""

    def __init__(self, error: HttpError) -> None:
        self.error = error
        self.removed: list[Path] = []

    def post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        raise self.error

    def renew(self, stored: Token) -> Token:
        return valid_token(
            _CLIENT,
            stored,
            token_path=_PATH,
            post_form=self.post_form,
            write_token=lambda path, text: None,
            remove_token=self.removed.append,
            now=lambda: _NOW,
        )


def test_an_answer_naming_invalid_grant_raises_the_refused_error() -> None:
    with pytest.raises(RenewalRefusedError):
        _Effects(HttpError(400, '{"error": "invalid_grant"}', error_name="invalid_grant")).renew(
            _EXPIRED
        )


def test_an_answer_naming_invalid_grant_removes_the_stored_token() -> None:
    effects = _Effects(HttpError(400, '{"error": "invalid_grant"}', error_name="invalid_grant"))
    with pytest.raises(RenewalRefusedError):
        effects.renew(_EXPIRED)
    assert effects.removed == [_PATH]


def test_an_answer_naming_another_error_raises_a_renewal_error_that_is_no_refusal() -> None:
    with pytest.raises(RenewalError) as raised:
        _Effects(HttpError(400, _OTHER_TEXT, error_name="invalid_client")).renew(_EXPIRED)
    assert not isinstance(raised.value, RenewalRefusedError)


def test_an_answer_naming_another_error_keeps_the_stored_token() -> None:
    effects = _Effects(HttpError(400, _OTHER_TEXT, error_name="invalid_client"))
    with pytest.raises(RenewalError):
        effects.renew(_EXPIRED)
    assert effects.removed == []


def test_an_answer_naming_another_error_gives_its_cause_in_the_message() -> None:
    with pytest.raises(RenewalError, match="HTTP 400: " + r'\{"error": "invalid_client"'):
        _Effects(HttpError(400, _OTHER_TEXT, error_name="invalid_client")).renew(_EXPIRED)


def test_an_answer_that_names_no_error_keeps_the_stored_token() -> None:
    effects = _Effects(HttpError(400, "invalid_grant"))
    with pytest.raises(RenewalError):
        effects.renew(_EXPIRED)
    assert effects.removed == []


def test_an_invalid_grant_that_is_no_400_raises_a_renewal_error_that_is_no_refusal() -> None:
    with pytest.raises(RenewalError) as raised:
        _Effects(HttpError(500, "invalid_grant", error_name="invalid_grant")).renew(_EXPIRED)
    assert not isinstance(raised.value, RenewalRefusedError)
