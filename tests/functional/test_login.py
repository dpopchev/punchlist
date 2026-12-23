"""The criterion of S-0002: the first run of gtasks connects an account through the browser.

Every effect of `run` is a fake: no test reaches Google, opens a browser or binds a port.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from gtasks.login import run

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
# What `rand` gives in order: the state, then the PKCE verifier (RFC 7636, appendix B).
_RANDOM = ["the-state", "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"]
_CHALLENGE = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
_CODE = "the-code"
_ACCESS = "the-access-part"
_REFRESH = "the-refresh-part"


@dataclass
class _Effects:
    """The fakes of one run and what they recorded."""

    client_text: str | None = None
    lines: list[str] = field(default_factory=list)
    opened_urls: list[str] = field(default_factory=list)
    loopbacks_opened: list[bool] = field(default_factory=list)
    posts: list[tuple[str, Mapping[str, str]]] = field(default_factory=list)
    written: list[tuple[Path, str]] = field(default_factory=list)
    bearers: list[str] = field(default_factory=list)
    redirect_state: str | None = None  # None: the redirect carries the state the run sent
    states: list[str] = field(default_factory=list)
    status: int | None = None  # the status of the run, once the fixture has run it

    def rand(self, size: int) -> str:
        value = _RANDOM[len(self.states)]
        self.states.append(value)
        return value

    def read_text(self, path: Path) -> str:
        if self.client_text is None:
            raise FileNotFoundError(path)
        return self.client_text

    def open_loopback(self) -> tuple[int, Callable[[float], dict[str, str]]]:
        self.loopbacks_opened.append(True)
        state = self.states[0] if self.redirect_state is None else self.redirect_state
        return 5000, lambda timeout: {"code": _CODE, "state": state}

    def post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posts.append((url, data))
        return {"access_token": _ACCESS, "refresh_token": _REFRESH, "expires_in": 3600}

    def get_json(self, url: str, bearer: str) -> dict[str, object]:
        self.bearers.append(bearer)
        return {"items": [{"title": "Home"}, {"title": "Work"}]}

    def write_token(self, path: Path, text: str) -> None:
        self.written.append((path, text))

    def run(self) -> int:
        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            read_text=self.read_text,
            open_loopback=self.open_loopback,
            open_browser=lambda url: self.opened_urls.append(url),
            post_form=self.post_form,
            get_json=self.get_json,
            write_token=self.write_token,
            now=lambda: 1000.0,
            rand=self.rand,
            out=self.lines.append,
        )


class TestWithNoClientFile:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(client_text=None)

    def test_the_steps_to_make_one_are_given(self, effects: _Effects) -> None:
        effects.run()
        assert any("console.cloud.google.com" in line for line in effects.lines)

    def test_the_steps_name_where_to_put_the_file(self, effects: _Effects) -> None:
        effects.run()
        assert any(str(_CLIENT_PATH) in line for line in effects.lines)

    def test_no_loopback_is_opened(self, effects: _Effects) -> None:
        effects.run()
        assert effects.loopbacks_opened == []

    def test_the_browser_is_not_opened(self, effects: _Effects) -> None:
        effects.run()
        assert effects.opened_urls == []

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.run() == 1


class TestWithABrokenClientFile:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(client_text="{not json")

    def test_the_browser_is_not_opened(self, effects: _Effects) -> None:
        effects.run()
        assert effects.opened_urls == []

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.run() == 1


class TestOnceTheAccountApproves:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(client_text=_CLIENT_TEXT)
        effects.status = effects.run()
        return effects

    def _query(self, effects: _Effects) -> dict[str, list[str]]:
        return parse_qs(urlsplit(effects.opened_urls[0]).query)

    def test_the_browser_gets_the_consent_page_of_the_client(self, effects: _Effects) -> None:
        assert effects.opened_urls[0].startswith("https://accounts.example/auth?")

    def test_the_consent_url_holds_the_scope(self, effects: _Effects) -> None:
        assert self._query(effects)["scope"] == ["https://www.googleapis.com/auth/tasks"]

    def test_the_consent_url_holds_the_challenge(self, effects: _Effects) -> None:
        assert self._query(effects)["code_challenge"] == [_CHALLENGE]

    def test_the_consent_url_is_also_given_to_the_console(self, effects: _Effects) -> None:
        assert any(effects.opened_urls[0] in line for line in effects.lines)

    def test_the_code_is_exchanged_at_the_token_endpoint(self, effects: _Effects) -> None:
        assert effects.posts[0][0] == "https://oauth.example/token"

    def test_the_exchange_holds_the_code_and_the_verifier(self, effects: _Effects) -> None:
        form = effects.posts[0][1]
        assert (form["code"], form["code_verifier"]) == (_CODE, _RANDOM[1])

    def test_the_titles_are_given_to_the_console(self, effects: _Effects) -> None:
        assert [line for line in effects.lines if line in ("Home", "Work")] == ["Home", "Work"]

    def test_the_lists_are_read_with_the_access_part(self, effects: _Effects) -> None:
        assert effects.bearers == [_ACCESS]

    def test_the_token_is_written_at_the_token_path(self, effects: _Effects) -> None:
        assert [path for path, _ in effects.written] == [_TOKEN_PATH]

    def test_the_stored_token_holds_the_refresh_part(self, effects: _Effects) -> None:
        assert _REFRESH in effects.written[0][1]

    def test_no_secret_is_given_to_the_console(self, effects: _Effects) -> None:
        secrets = (_CODE, _RANDOM[1], _ACCESS, _REFRESH, "secret-1")
        assert [s for s in secrets if any(s in line for line in effects.lines)] == []

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestWhenTheRedirectCarriesAnotherState:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(client_text=_CLIENT_TEXT, redirect_state="other")
        effects.status = effects.run()
        return effects

    def test_no_token_is_stored(self, effects: _Effects) -> None:
        assert effects.written == []

    def test_the_code_is_not_exchanged(self, effects: _Effects) -> None:
        assert effects.posts == []

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1
