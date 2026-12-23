"""Tests for the pure part of gtasks.login -- PKCE, the consent URL, the exchange, the callback."""

from urllib.parse import parse_qs, urlsplit

import pytest

from gtasks.client import Client
from gtasks.login import (
    LoginError,
    consent_url,
    exchange_form,
    parse_callback,
    pkce_pair,
    refresh_form,
)

pytestmark = pytest.mark.model

_CLIENT = Client("id-1", "secret-1", "https://accounts.example/auth", "https://oauth.example/token")
# The verifier and challenge of RFC 7636, appendix B.
_VERIFIER = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
_CHALLENGE = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def _params() -> dict[str, list[str]]:
    url = consent_url(_CLIENT, "http://127.0.0.1:5000", _CHALLENGE, "st")
    return parse_qs(urlsplit(url).query)


def test_refresh_form_holds_the_fields_of_a_refresh() -> None:
    assert refresh_form(_CLIENT, "rt-1") == {
        "grant_type": "refresh_token",
        "refresh_token": "rt-1",
        "client_id": "id-1",
        "client_secret": "secret-1",
    }


def test_the_challenge_is_pinned_to_the_vector_of_rfc_7636() -> None:
    assert pkce_pair(lambda size: _VERIFIER).challenge == _CHALLENGE


def test_the_verifier_is_the_random_text() -> None:
    assert pkce_pair(lambda size: _VERIFIER).verifier == _VERIFIER


def test_the_url_is_at_the_auth_uri_of_the_client() -> None:
    url = consent_url(_CLIENT, "http://127.0.0.1:5000", _CHALLENGE, "st")
    assert url.startswith("https://accounts.example/auth?")


def test_the_url_asks_for_a_code() -> None:
    assert _params()["response_type"] == ["code"]


def test_the_url_holds_the_client_id() -> None:
    assert _params()["client_id"] == ["id-1"]


def test_the_url_holds_the_redirect_uri() -> None:
    assert _params()["redirect_uri"] == ["http://127.0.0.1:5000"]


def test_the_url_holds_the_tasks_scope() -> None:
    assert _params()["scope"] == ["https://www.googleapis.com/auth/tasks"]


def test_the_url_holds_the_challenge() -> None:
    assert _params()["code_challenge"] == [_CHALLENGE]


def test_the_url_holds_the_challenge_method() -> None:
    assert _params()["code_challenge_method"] == ["S256"]


def test_the_url_holds_the_state() -> None:
    assert _params()["state"] == ["st"]


def test_the_url_asks_for_offline_access() -> None:
    assert _params()["access_type"] == ["offline"]


def test_the_url_asks_for_consent_at_every_login() -> None:
    assert _params()["prompt"] == ["consent"]


def test_the_exchange_form_holds_the_fields_of_the_authorization_code_grant() -> None:
    form = exchange_form(_CLIENT, "the-code", _VERIFIER, "http://127.0.0.1:5000")
    assert form == {
        "grant_type": "authorization_code",
        "code": "the-code",
        "code_verifier": _VERIFIER,
        "redirect_uri": "http://127.0.0.1:5000",
        "client_id": "id-1",
        "client_secret": "secret-1",
    }


def test_the_callback_gives_its_code() -> None:
    assert parse_callback({"code": "c", "state": "st"}, "st") == "c"


def test_a_callback_with_another_state_is_refused() -> None:
    with pytest.raises(LoginError):
        parse_callback({"code": "c", "state": "other"}, "st")


def test_a_callback_with_no_state_is_refused() -> None:
    with pytest.raises(LoginError):
        parse_callback({"code": "c"}, "st")


def test_a_callback_with_an_error_is_refused() -> None:
    with pytest.raises(LoginError):
        parse_callback({"error": "access_denied", "state": "st"}, "st")


def test_a_callback_with_no_code_is_refused() -> None:
    with pytest.raises(LoginError):
        parse_callback({"state": "st"}, "st")
