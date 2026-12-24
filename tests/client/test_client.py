"""Tests for punchlist.client -- the Google Desktop app client file and its setup steps."""

import json
from pathlib import Path

import pytest

from punchlist.client import Client, ClientError, parse_client, setup_steps

pytestmark = pytest.mark.model

_VALID = {
    "installed": {
        "client_id": "id-1",
        "client_secret": "secret-1",
        "auth_uri": "https://accounts.example/auth",
        "token_uri": "https://oauth.example/token",
    }
}


def test_a_valid_file_parses() -> None:
    assert parse_client(json.dumps(_VALID)) == Client(
        client_id="id-1",
        client_secret="secret-1",
        auth_uri="https://accounts.example/auth",
        token_uri="https://oauth.example/token",
    )


def test_a_missing_key_is_refused() -> None:
    broken = {"installed": {k: v for k, v in _VALID["installed"].items() if k != "client_id"}}
    with pytest.raises(ClientError):
        parse_client(json.dumps(broken))


def test_a_file_with_no_installed_key_is_refused() -> None:
    with pytest.raises(ClientError):
        parse_client(json.dumps({"web": _VALID["installed"]}))


def test_text_that_is_no_json_is_refused() -> None:
    with pytest.raises(ClientError):
        parse_client("{not json")


def test_json_that_is_no_object_is_refused() -> None:
    with pytest.raises(ClientError):
        parse_client("[1, 2]")


class TestSetupSteps:
    steps = setup_steps(Path("/somewhere/client.json"))

    def test_names_the_console(self) -> None:
        assert "console.cloud.google.com" in "\n".join(self.steps)

    def test_names_the_desktop_app_type(self) -> None:
        assert "Desktop app" in "\n".join(self.steps)

    def test_ends_by_naming_the_path(self) -> None:
        assert "/somewhere/client.json" in self.steps[-1]
