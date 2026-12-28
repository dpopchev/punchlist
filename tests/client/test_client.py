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
    flat = " ".join(" ".join(steps).split())

    def test_the_six_steps_are_numbered_in_order(self) -> None:
        numbers = [line.split(" ")[0] for line in self.steps if line[:1].isdigit()]
        assert numbers == ["1.", "2.", "3.", "4.", "5.", "6."]

    def test_names_the_console(self) -> None:
        assert "console.cloud.google.com" in "\n".join(self.steps)

    def test_step_three_sets_the_audience_to_external(self) -> None:
        assert "Audience to External" in self.flat

    def test_step_three_leaves_the_publishing_status_at_testing(self) -> None:
        assert "leave Publishing status as Testing" in self.flat

    def test_step_four_adds_the_test_user(self) -> None:
        assert "Audience -> Test users -> + Add users, add your address" in self.flat

    def test_step_five_names_the_desktop_app_type(self) -> None:
        assert "Application type: Desktop app" in self.flat

    def test_step_six_names_the_path(self) -> None:
        assert "/somewhere/client.json" in "\n".join(self.steps)

    def test_the_closing_lines_say_only_the_test_users_can_sign_in(self) -> None:
        assert "only the listed test users can sign in" in self.flat

    def test_the_closing_lines_say_the_login_is_asked_again_after_seven_days(self) -> None:
        assert "asks for the login again after seven days." in self.flat

    def test_every_line_is_at_most_100_characters(self) -> None:
        assert all(len(line) <= 100 for line in self.steps)

    def test_every_line_is_ascii(self) -> None:
        assert all(line.isascii() for line in self.steps)
