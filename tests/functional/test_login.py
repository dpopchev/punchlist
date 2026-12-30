"""The criterion of S-0002: the first run of punch connects an account through the browser.

Every effect of `run` is a fake: no test reaches Google, opens a browser or binds a port.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from punchlist.http_json import HttpError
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
    opens_browser: bool = True  # the value the run is given for the browser option
    redirect_state: str | None = None  # None: the redirect carries the state the run sent
    states: list[str] = field(default_factory=list)
    status: int | None = None  # the status of the run, once the fixture has run it
    token_text: str | None = None  # the stored token; None: no file at the token path
    post_answer: dict[str, object] | None = None  # None: the answer of an accepted exchange
    post_error: HttpError | None = None  # raised by the post instead of an answer
    lists_error: HttpError | None = None  # raised by the lists read instead of an answer
    removed: list[Path] = field(default_factory=list)
    wait_seconds: float = 300.0  # the wait the run is given
    waits: list[float] = field(default_factory=list)  # the timeouts the loopback was asked to wait

    def rand(self, size: int) -> str:
        value = _RANDOM[len(self.states)]
        self.states.append(value)
        return value

    def read_text(self, path: Path) -> str:
        text = self.token_text if path == _TOKEN_PATH else self.client_text
        if text is None:
            raise FileNotFoundError(path)
        return text

    def remove_token(self, path: Path) -> None:
        self.removed.append(path)

    def open_loopback(self) -> tuple[int, Callable[[float], dict[str, str]]]:
        self.loopbacks_opened.append(True)
        state = self.states[0] if self.redirect_state is None else self.redirect_state

        def wait(timeout: float) -> dict[str, str]:
            self.waits.append(timeout)
            return {"code": _CODE, "state": state}

        return 5000, wait

    def post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posts.append((url, data))
        if self.post_error is not None:
            raise self.post_error
        if self.post_answer is not None:
            return self.post_answer
        return {"access_token": _ACCESS, "refresh_token": _REFRESH, "expires_in": 3600}

    def get_json(self, url: str, bearer: str) -> dict[str, object]:
        self.bearers.append(bearer)
        if self.lists_error is not None:
            raise self.lists_error
        return {"items": [{"title": "Home"}, {"title": "Work"}]}

    def write_token(self, path: Path, text: str) -> None:
        self.written.append((path, text))

    def run(self) -> int:
        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            read_text=self.read_text,
            open_loopback=self.open_loopback,
            opens_browser=self.opens_browser,
            wait_seconds=self.wait_seconds,
            open_browser=lambda url: self.opened_urls.append(url),
            post_form=self.post_form,
            get_json=self.get_json,
            write_token=self.write_token,
            remove_token=self.remove_token,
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


_CAPTION = "Open this URL in a browser to log in:"
_LINK_PREFIX = "https://accounts.example/auth?"


class TestWithNoBrowserOption:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(client_text=_CLIENT_TEXT, opens_browser=False)
        effects.status = effects.run()
        return effects

    def test_the_caption_is_given_to_the_console(self, effects: _Effects) -> None:
        assert _CAPTION in effects.lines

    def test_the_link_is_given_on_a_line_of_its_own(self, effects: _Effects) -> None:
        assert any(line.startswith(_LINK_PREFIX) for line in effects.lines)

    def test_no_browser_is_opened(self, effects: _Effects) -> None:
        assert effects.opened_urls == []

    def test_the_token_is_stored(self, effects: _Effects) -> None:
        assert len(effects.written) == 1

    def test_the_titles_are_given_to_the_console(self, effects: _Effects) -> None:
        assert [line for line in effects.lines if line in ("Home", "Work")] == ["Home", "Work"]

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestWithTheBrowserOption:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(client_text=_CLIENT_TEXT, opens_browser=True)
        effects.status = effects.run()
        return effects

    def test_the_link_is_given_to_the_console(self, effects: _Effects) -> None:
        assert any(line.startswith(_LINK_PREFIX) for line in effects.lines)

    def test_the_browser_is_opened_with_that_same_link(self, effects: _Effects) -> None:
        links = [line for line in effects.lines if line.startswith(_LINK_PREFIX)]
        assert effects.opened_urls == links

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestTheWaitIsTheSettingGiven:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(client_text=_CLIENT_TEXT, wait_seconds=42.0)
        effects.status = effects.run()
        return effects

    def test_the_loopback_is_asked_for_the_wait_given_to_run(self, effects: _Effects) -> None:
        assert effects.waits == [42.0]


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


_STORED_ACCESS = "stored-access-part"
_STORED_REFRESH = "stored-refresh-part"
_NEW_ACCESS = "renewed-access-part"
_PUBLISHING_TESTING = "publishing status Testing"


def _stored(expires_at: float) -> str:
    return token_to_text(Token(_STORED_ACCESS, _STORED_REFRESH, expires_at))


class TestWhenTheStoredAccessPartIsStillValid:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(client_text=_CLIENT_TEXT, token_text=_stored(5000.0))
        effects.status = effects.run()
        return effects

    def test_the_titles_reach_the_console(self, effects: _Effects) -> None:
        assert [line for line in effects.lines if line in ("Home", "Work")] == ["Home", "Work"]

    def test_the_lists_are_read_with_the_stored_access_part(self, effects: _Effects) -> None:
        assert effects.bearers == [_STORED_ACCESS]

    def test_nothing_is_posted(self, effects: _Effects) -> None:
        assert effects.posts == []

    def test_the_browser_is_never_opened(self, effects: _Effects) -> None:
        assert effects.opened_urls == []

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestWhenTheRefreshIsAccepted:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(
            client_text=_CLIENT_TEXT,
            token_text=_stored(500.0),
            post_answer={"access_token": _NEW_ACCESS, "expires_in": 3600},
        )
        effects.status = effects.run()
        return effects

    def test_the_titles_reach_the_console(self, effects: _Effects) -> None:
        assert [line for line in effects.lines if line in ("Home", "Work")] == ["Home", "Work"]

    def test_the_refresh_is_posted_to_the_token_uri(self, effects: _Effects) -> None:
        assert effects.posts[0][0] == "https://oauth.example/token"

    def test_the_form_is_a_refresh_with_the_stored_refresh_part(self, effects: _Effects) -> None:
        form = effects.posts[0][1]
        assert (form["grant_type"], form["refresh_token"]) == ("refresh_token", _STORED_REFRESH)

    def test_the_lists_are_read_with_the_renewed_access_part(self, effects: _Effects) -> None:
        assert effects.bearers == [_NEW_ACCESS]

    def test_the_stored_token_keeps_its_refresh_part(self, effects: _Effects) -> None:
        assert _STORED_REFRESH in effects.written[0][1]

    def test_the_renewed_token_is_written_at_the_token_path(self, effects: _Effects) -> None:
        assert [path for path, _ in effects.written] == [_TOKEN_PATH]

    def test_the_browser_is_never_opened(self, effects: _Effects) -> None:
        assert effects.opened_urls == []

    def test_no_loopback_is_opened(self, effects: _Effects) -> None:
        assert effects.loopbacks_opened == []

    def test_no_secret_reaches_the_console(self, effects: _Effects) -> None:
        secrets = (_STORED_ACCESS, _STORED_REFRESH, _NEW_ACCESS, "secret-1")
        assert [s for s in secrets if any(s in line for line in effects.lines)] == []

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestWhenTheRefreshIsRefused:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(
            client_text=_CLIENT_TEXT,
            token_text=_stored(500.0),
            post_error=HttpError(400, '{"error": "invalid_grant"}', error_name="invalid_grant"),
        )
        effects.status = effects.run()
        return effects

    def test_the_token_is_removed_once(self, effects: _Effects) -> None:
        assert effects.removed == [_TOKEN_PATH]

    def test_the_lines_hold_the_cause_of_the_publishing_status(self, effects: _Effects) -> None:
        assert any(_PUBLISHING_TESTING in line for line in effects.lines)

    def test_the_lines_say_the_login_is_needed_again(self, effects: _Effects) -> None:
        assert any(line.startswith("The login is needed again") for line in effects.lines)

    def test_the_first_line_ends_with_run_punch_login_again(self, effects: _Effects) -> None:
        assert effects.lines[0].endswith("Run punch login again.")

    def test_no_line_holds_a_traceback(self, effects: _Effects) -> None:
        assert not any("Traceback" in line for line in effects.lines)

    def test_no_login_starts(self, effects: _Effects) -> None:
        assert (effects.loopbacks_opened, effects.opened_urls) == ([], [])

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1


class TestWhenTheRefreshFailsForAnotherReason:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(
            client_text=_CLIENT_TEXT,
            token_text=_stored(500.0),
            post_error=HttpError(500, "backend error"),
        )
        effects.status = effects.run()
        return effects

    def test_the_token_is_kept(self, effects: _Effects) -> None:
        assert effects.removed == []

    def test_the_failure_is_given_to_the_console(self, effects: _Effects) -> None:
        assert any(line.startswith("The renewal of the login failed:") for line in effects.lines)

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1


class TestListingRefusedAfterTheExchange:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(
            client_text=_CLIENT_TEXT,
            lists_error=HttpError(403, "the Google Tasks API is not enabled"),
        )
        effects.status = effects.run()
        return effects

    def test_the_token_is_stored(self, effects: _Effects) -> None:
        assert len(effects.written) == 1

    def test_the_connected_line_is_given(self, effects: _Effects) -> None:
        assert "The account is connected and the token is stored." in effects.lines

    def test_the_reason_line_is_given(self, effects: _Effects) -> None:
        assert (
            "The task lists could not be read: HTTP 403: the Google Tasks API is not enabled"
            in effects.lines
        )

    def test_no_line_says_the_login_failed(self, effects: _Effects) -> None:
        assert not any(line.startswith("The login failed") for line in effects.lines)

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1


class TestListingRefusedOnAStoredToken:
    @pytest.fixture
    def effects(self) -> _Effects:
        effects = _Effects(
            client_text=_CLIENT_TEXT,
            token_text=_stored(5000.0),
            lists_error=HttpError(403, "the Google Tasks API is not enabled"),
        )
        effects.status = effects.run()
        return effects

    def test_the_reason_line_is_given(self, effects: _Effects) -> None:
        assert (
            "The task lists could not be read: HTTP 403: the Google Tasks API is not enabled"
            in effects.lines
        )

    def test_the_connected_line_is_not_given(self, effects: _Effects) -> None:
        assert "The account is connected and the token is stored." not in effects.lines

    def test_the_stored_token_is_not_removed(self, effects: _Effects) -> None:
        assert effects.removed == []

    def test_no_token_is_written(self, effects: _Effects) -> None:
        assert effects.written == []

    def test_no_browser_is_opened(self, effects: _Effects) -> None:
        assert effects.opened_urls == []

    def test_no_loopback_is_opened(self, effects: _Effects) -> None:
        assert effects.loopbacks_opened == []

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1
