"""Tests for the renewal of the token -- valid_token and the form of the refresh grant."""

from collections.abc import Mapping
from pathlib import Path

import pytest

from punchlist.client import Client
from punchlist.http_json import HttpError
from punchlist.token import (
    RenewalError,
    RenewalRefusedError,
    Token,
    refresh_form,
    token_from_text,
    valid_token,
)

pytestmark = pytest.mark.command

_CLIENT = Client("id-1", "secret-1", "https://accounts.example/auth", "https://oauth.example/token")
_PATH = Path("token.json")
_NOW = 1000.0
_FRESH = Token("access-1", "refresh-1", _NOW + 60)
_EXPIRED = Token("access-0", "refresh-1", _NOW - 1)


class Effects:
    """The fakes of the effects: what was posted, written and removed."""

    def __init__(self, answer: dict[str, object] | HttpError) -> None:
        self.answer = answer
        self.posted: list[tuple[str, Mapping[str, str]]] = []
        self.written: list[tuple[Path, str]] = []
        self.removed: list[Path] = []

    def post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posted.append((url, data))
        if isinstance(self.answer, HttpError):
            raise self.answer
        return self.answer

    def valid_token(self, stored: Token) -> Token:
        return valid_token(
            _CLIENT,
            stored,
            token_path=_PATH,
            post_form=self.post_form,
            write_token=lambda path, text: self.written.append((path, text)),
            remove_token=self.removed.append,
            now=lambda: _NOW,
        )


_RENEWED = {"access_token": "access-2", "expires_in": 3600}


def test_refresh_form_holds_the_fields_of_a_refresh() -> None:
    assert refresh_form(_CLIENT, "rt-1") == {
        "grant_type": "refresh_token",
        "refresh_token": "rt-1",
        "client_id": "id-1",
        "client_secret": "secret-1",
    }


def test_a_token_still_valid_is_returned_as_it_is() -> None:
    assert Effects(_RENEWED).valid_token(_FRESH) == _FRESH


def test_a_token_still_valid_posts_nothing() -> None:
    effects = Effects(_RENEWED)
    effects.valid_token(_FRESH)
    assert effects.posted == []


def test_an_expired_token_is_renewed_with_the_new_access_part() -> None:
    assert Effects(_RENEWED).valid_token(_EXPIRED) == Token("access-2", "refresh-1", _NOW + 3600)


def test_an_expired_token_is_renewed_at_the_token_uri_with_the_refresh_form() -> None:
    effects = Effects(_RENEWED)
    effects.valid_token(_EXPIRED)
    assert effects.posted == [("https://oauth.example/token", refresh_form(_CLIENT, "refresh-1"))]


def test_the_renewed_token_is_stored() -> None:
    effects = Effects(_RENEWED)
    renewed = effects.valid_token(_EXPIRED)
    assert [token_from_text(text) for _, text in effects.written] == [renewed]


def test_a_refusal_raises_the_refused_error() -> None:
    with pytest.raises(RenewalRefusedError):
        Effects(
            HttpError(400, '{"error": "invalid_grant"}', error_name="invalid_grant")
        ).valid_token(_EXPIRED)


def test_a_refusal_removes_the_stored_token() -> None:
    effects = Effects(HttpError(400, '{"error": "invalid_grant"}', error_name="invalid_grant"))
    with pytest.raises(RenewalRefusedError):
        effects.valid_token(_EXPIRED)
    assert effects.removed == [_PATH]


def test_a_refusal_is_a_renewal_error() -> None:
    assert issubclass(RenewalRefusedError, RenewalError)


def test_a_failure_for_another_reason_raises_a_renewal_error_that_is_no_refusal() -> None:
    with pytest.raises(RenewalError) as raised:
        Effects(HttpError(500, "boom")).valid_token(_EXPIRED)
    assert not isinstance(raised.value, RenewalRefusedError)


def test_a_failure_for_another_reason_keeps_the_stored_token() -> None:
    effects = Effects(HttpError(500, "boom"))
    with pytest.raises(RenewalError):
        effects.valid_token(_EXPIRED)
    assert effects.removed == []


def test_an_answer_with_no_access_part_raises_a_renewal_error() -> None:
    with pytest.raises(RenewalError):
        Effects({"expires_in": 3600}).valid_token(_EXPIRED)


def test_a_failure_message_holds_the_error_text() -> None:
    with pytest.raises(RenewalError, match="HTTP 500: boom"):
        Effects(HttpError(500, "boom")).valid_token(_EXPIRED)
