"""Tests for punchlist.account -- the disconnect of the account, every effect a fake."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from punchlist.account import disconnect_account
from punchlist.http_json import HttpError
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_PATH = Path("/fake/state/token.json")
_ACCESS = "the-access-part"
_REFRESH = "the-refresh/part"
_STORED = token_to_text(Token(_ACCESS, _REFRESH, 5000.0))


@dataclass
class _Effects:
    """The fakes of one run and what they recorded."""

    token_text: str | None = _STORED  # None: no file at the token path
    post_error: HttpError | None = None
    posts: list[tuple[str, Mapping[str, str]]] = field(default_factory=list)
    removed: list[Path] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    status: int | None = None

    def read_text(self, path: Path) -> str:
        if self.token_text is None:
            raise FileNotFoundError(path)
        return self.token_text

    def post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posts.append((url, data))
        if self.post_error is not None:
            raise self.post_error
        return {}

    def remove_token(self, path: Path) -> None:
        self.removed.append(path)

    def run(self) -> _Effects:
        self.status = disconnect_account(
            token_path=_PATH,
            read_text=self.read_text,
            post_form=self.post_form,
            remove_token=self.remove_token,
            out=self.lines.append,
        )
        return self


class TestWithAToken:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects().run()

    def test_the_revoke_endpoint_is_posted(self, effects: _Effects) -> None:
        assert urlsplit(effects.posts[0][0])._replace(query="").geturl() == (
            "https://oauth2.googleapis.com/revoke"
        )

    def test_the_refresh_part_is_its_token_parameter(self, effects: _Effects) -> None:
        assert parse_qs(urlsplit(effects.posts[0][0]).query) == {"token": [_REFRESH]}

    def test_the_form_is_empty(self, effects: _Effects) -> None:
        assert dict(effects.posts[0][1]) == {}

    def test_the_file_is_removed(self, effects: _Effects) -> None:
        assert effects.removed == [_PATH]

    def test_the_line_says_it_is_disconnected(self, effects: _Effects) -> None:
        assert effects.lines == ["The account is disconnected."]

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestWhenGoogleHoldsTheTokenInvalid:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(post_error=HttpError(400, "invalid_token")).run()

    def test_the_file_is_removed(self, effects: _Effects) -> None:
        assert effects.removed == [_PATH]

    def test_the_line_says_it_is_disconnected(self, effects: _Effects) -> None:
        assert effects.lines == ["The account is disconnected."]

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


_NAMED_OTHER = (
    '{"error": "invalid_client", "error_description": "invalid_token is named in this text only."}'
)
_XFAIL_BY_NAME = pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="the logout decides by the text of the error; the fix decides by its name",
)


class TestWhenGoogleNamesAnotherErrorWithTheWordInItsText:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(post_error=HttpError(400, _NAMED_OTHER, error_name="invalid_client")).run()

    def test_the_file_is_removed(self, effects: _Effects) -> None:
        assert effects.removed == [_PATH]

    @_XFAIL_BY_NAME
    def test_the_lines_tell_how_to_end_the_access(self, effects: _Effects) -> None:
        assert effects.lines == [
            "The access could not be revoked at Google.",
            "Remove punch under the third-party access of the Google account to end it.",
        ]

    @_XFAIL_BY_NAME
    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1


class TestWhenGoogleRefusesForAnotherReason:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(post_error=HttpError(400, "invalid_request")).run()

    def test_the_file_is_removed(self, effects: _Effects) -> None:
        assert effects.removed == [_PATH]

    def test_the_lines_tell_how_to_end_the_access(self, effects: _Effects) -> None:
        assert effects.lines == [
            "The access could not be revoked at Google.",
            "Remove punch under the third-party access of the Google account to end it.",
        ]

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1


class TestWhenTheRevokeFails:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(post_error=HttpError(500, "down")).run()

    def test_the_file_is_removed(self, effects: _Effects) -> None:
        assert effects.removed == [_PATH]

    def test_the_lines_tell_how_to_end_the_access(self, effects: _Effects) -> None:
        assert effects.lines == [
            "The access could not be revoked at Google.",
            "Remove punch under the third-party access of the Google account to end it.",
        ]

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.status == 1


class TestWithNoTokenFile:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(token_text=None).run()

    def test_nothing_is_posted(self, effects: _Effects) -> None:
        assert effects.posts == []

    def test_the_line_says_no_account_is_connected(self, effects: _Effects) -> None:
        assert effects.lines == ["No account is connected."]

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestWithABrokenTokenFile:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(token_text="{not json").run()

    def test_nothing_is_posted(self, effects: _Effects) -> None:
        assert effects.posts == []

    def test_the_file_is_removed(self, effects: _Effects) -> None:
        assert effects.removed == [_PATH]

    def test_the_line_says_the_file_was_removed(self, effects: _Effects) -> None:
        assert effects.lines == ["A broken token file was removed. No account is connected."]

    def test_the_status_is_0(self, effects: _Effects) -> None:
        assert effects.status == 0


class TestTheTokenIsNeverShown:
    @pytest.fixture(params=[None, HttpError(400, "x"), HttpError(500, "y")])
    def effects(self, request: pytest.FixtureRequest) -> _Effects:
        return _Effects(post_error=request.param).run()

    def test_no_line_holds_a_part_of_the_token(self, effects: _Effects) -> None:
        assert [line for line in effects.lines if _REFRESH in line or _ACCESS in line] == []
