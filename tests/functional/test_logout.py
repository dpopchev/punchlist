"""The criterion of S-0004: gtasks logout disconnects the account, and the next run logs in again.

Every effect is a fake: no test reaches Google, opens a browser or binds a port.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from punchlist.account import disconnect_account
from punchlist.login import run
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.functional

_CLIENT_PATH = Path("/fake/config/client.json")
_TOKEN_PATH = Path("/fake/state/token.json")
_CLIENT_TEXT = json.dumps(
    {
        "installed": {
            "client_id": "id-1",
            "client_secret": "secret-1",
            "auth_uri": "https://accounts.example/auth",
            "token_uri": "https://oauth.example/token",
        }
    }
)
_REFRESH = "the-refresh-part"


@dataclass
class _Machine:
    """One machine: its files, and what the effects recorded."""

    files: dict[Path, str] = field(default_factory=dict)
    posts: list[tuple[str, Mapping[str, str]]] = field(default_factory=list)
    opened_urls: list[str] = field(default_factory=list)
    states: int = 0

    def read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def remove_token(self, path: Path) -> None:
        self.files.pop(path, None)

    def post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posts.append((url, data))
        return {"access_token": "a2", "refresh_token": "r2", "expires_in": 3600}

    def rand(self, size: int) -> str:
        self.states += 1
        return "the-state" if self.states == 1 else "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"

    def open_loopback(self) -> tuple[int, Callable[[float], dict[str, str]]]:
        return 5000, lambda timeout: {"code": "c", "state": "the-state"}

    def write_token(self, path: Path, text: str) -> None:
        self.files[path] = text

    def logout(self) -> int:
        return disconnect_account(
            token_path=_TOKEN_PATH,
            read_text=self.read_text,
            post_form=self.post_form,
            remove_token=self.remove_token,
            out=lambda line: None,
        )

    def login(self) -> int:
        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            read_text=self.read_text,
            open_loopback=self.open_loopback,
            opens_browser=True,
            wait_seconds=300.0,
            open_browser=self.opened_urls.append,
            post_form=self.post_form,
            get_json=lambda url, bearer: {"items": []},
            write_token=self.write_token,
            remove_token=self.remove_token,
            now=lambda: 1000.0,
            rand=self.rand,
            out=lambda line: None,
        )


class TestAfterTheLogoutOfAStoredToken:
    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _Machine(
            files={
                _CLIENT_PATH: _CLIENT_TEXT,
                _TOKEN_PATH: token_to_text(Token("acc", _REFRESH, 5000.0)),
            }
        )
        machine.logout()
        machine.login()
        return machine

    def test_the_revoke_request_was_posted(self, machine: _Machine) -> None:
        assert machine.posts[0][0].startswith("https://oauth2.googleapis.com/revoke?")

    def test_the_token_was_removed_before_the_new_login(self, machine: _Machine) -> None:
        assert machine.posts[1][0] == "https://oauth.example/token"

    def test_the_browser_is_opened_again(self, machine: _Machine) -> None:
        assert len(machine.opened_urls) == 1
