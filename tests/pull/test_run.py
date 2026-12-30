"""Tests for the run of the pull -- every effect a fake over invented data."""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from punchlist.http_json import HttpError
from punchlist.pull import run
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_CLIENT_PATH = Path("client.json")
_TOKEN_PATH = Path("token.json")
_STORE_PATH = Path("store.json")
_API = "http://api.example/tasks/v1"
_NOW = 1000.0
_CLIENT_TEXT = json.dumps(
    {
        "installed": {
            "client_id": "id-1",
            "client_secret": "SECRET-CLIENT",
            "auth_uri": "https://accounts.example/auth",
            "token_uri": "https://oauth.example/token",
        }
    }
)
_FRESH = token_to_text(Token("ACCESS-1", "REFRESH-1", _NOW + 60))
_EXPIRED = token_to_text(Token("ACCESS-0", "REFRESH-1", _NOW - 1))
_NOTE = "SECRET-NOTE-WORDS"


def _good_pages() -> dict[str, dict[str, object]]:
    return {
        "/tasks/v1/users/@me/lists": {"items": [{"id": "l1", "title": "Home"}]},
        "/tasks/v1/lists/l1/tasks": {
            "items": [
                {"id": "a", "title": "one", "notes": _NOTE},
                {"id": "b", "title": "two"},
            ]
        },
    }


class Pull:
    """One run of the pull over fakes; it records what each effect was given."""

    def __init__(
        self,
        *,
        files: dict[Path, str] | None = None,
        pages: dict[str, dict[str, object]] | None = None,
        renewal: dict[str, object] | HttpError | None = None,
        write_error: OSError | None = None,
    ) -> None:
        self.files = {_CLIENT_PATH: _CLIENT_TEXT, _TOKEN_PATH: _FRESH} if files is None else files
        self.pages = _good_pages() if pages is None else pages
        self.renewal = (
            renewal if renewal is not None else {"access_token": "ACCESS-2", "expires_in": 60}
        )
        self.write_error = write_error
        self.lines: list[str] = []
        self.bearers: list[str] = []
        self.posted: list[str] = []
        self.removed: list[Path] = []
        self.token_writes: list[str] = []
        self.store_writes: list[str] = []
        self.status = self._run()

    def _read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def _post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posted.append(url)
        if isinstance(self.renewal, HttpError):
            raise self.renewal
        return self.renewal

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        self.bearers.append(bearer)
        path = url.split("?")[0].removeprefix("http://api.example")
        if path not in self.pages:
            raise HttpError(500, "boom")
        return self.pages[path]

    def _write_text(self, path: Path, text: str) -> None:
        if self.write_error is not None:
            raise self.write_error
        self.store_writes.append(text)

    def _run(self) -> int:
        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            write_token=lambda path, text: self.token_writes.append(text),
            remove_token=self.removed.append,
            write_text=self._write_text,
            now=lambda: _NOW,
            out=self.lines.append,
        )


class TestAHappyRun:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull()

    def test_the_status_is_zero(self, pull: Pull) -> None:
        assert pull.status == 0

    def test_the_counts_line_is_given(self, pull: Pull) -> None:
        assert pull.lines == ["Stored 1 task list and 2 tasks."]

    def test_the_bearer_of_the_token_is_used(self, pull: Pull) -> None:
        assert set(pull.bearers) == {"ACCESS-1"}

    def test_no_renewal_is_posted(self, pull: Pull) -> None:
        assert pull.posted == []

    def test_the_store_is_written_once(self, pull: Pull) -> None:
        assert len(pull.store_writes) == 1


class TestAnExpiredToken:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(files={_CLIENT_PATH: _CLIENT_TEXT, _TOKEN_PATH: _EXPIRED})

    def test_the_renewal_is_posted(self, pull: Pull) -> None:
        assert pull.posted == ["https://oauth.example/token"]

    def test_the_renewed_bearer_is_used(self, pull: Pull) -> None:
        assert set(pull.bearers) == {"ACCESS-2"}


class TestNoStoredToken:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(files={_CLIENT_PATH: _CLIENT_TEXT})

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_the_line_says_to_log_in_first(self, pull: Pull) -> None:
        assert pull.lines == ["No login is stored. Run punch login first."]

    def test_nothing_of_the_account_is_read(self, pull: Pull) -> None:
        assert pull.bearers == []


def test_a_token_file_that_holds_no_token_says_to_log_in_first() -> None:
    pull = Pull(files={_CLIENT_PATH: _CLIENT_TEXT, _TOKEN_PATH: "not a token"})
    assert pull.lines == ["No login is stored. Run punch login first."]


class TestAMissingClient:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(files={_TOKEN_PATH: _FRESH})

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_the_line_names_the_client_file_and_points_to_punch_login(self, pull: Pull) -> None:
        assert pull.lines == [
            "The client file is missing or unusable: client.json. "
            "Run punch login to see how to make one."
        ]


class TestAnUnusableClient:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(files={_CLIENT_PATH: "not a client", _TOKEN_PATH: _FRESH})

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_the_line_names_the_client_file_and_points_to_punch_login(self, pull: Pull) -> None:
        assert pull.lines == [
            "The client file is missing or unusable: client.json. "
            "Run punch login to see how to make one."
        ]


class TestARefusedRequest:
    @pytest.fixture
    def pull(self) -> Pull:
        pages = _good_pages()
        del pages["/tasks/v1/lists/l1/tasks"]
        return Pull(pages=pages)

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_the_store_is_not_written(self, pull: Pull) -> None:
        assert pull.store_writes == []

    def test_the_reason_line_is_given(self, pull: Pull) -> None:
        assert pull.lines == [
            "The task lists and tasks could not be read: HTTP 500: boom. The store is as it was."
        ]


class TestAPageWhoseItemsIsNoList:
    @pytest.fixture
    def pull(self) -> Pull:
        pages = _good_pages()
        pages["/tasks/v1/lists/l1/tasks"] = {"items": "not a list"}
        return Pull(pages=pages)

    def test_items_is_no_list_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_items_is_no_list_store_is_not_written(self, pull: Pull) -> None:
        assert pull.store_writes == []

    def test_items_is_no_list_reason_line_is_given(self, pull: Pull) -> None:
        assert pull.lines == [
            "The answer of Google could not be read: the page has an items key that is no list. "
            "The store is as it was."
        ]


class TestAStoreThatCannotBeWritten:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(write_error=PermissionError("denied"))

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_the_reason_line_is_given(self, pull: Pull) -> None:
        assert pull.lines == ["The store could not be written: denied. The store is as it was."]


class TestARefusedRenewal:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(
            files={_CLIENT_PATH: _CLIENT_TEXT, _TOKEN_PATH: _EXPIRED},
            renewal=HttpError(400, '{"error": "invalid_grant"}', error_name="invalid_grant"),
        )

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_the_token_is_removed(self, pull: Pull) -> None:
        assert pull.removed == [_TOKEN_PATH]

    def test_no_store_is_written(self, pull: Pull) -> None:
        assert pull.store_writes == []

    def test_the_line_says_to_log_in_again(self, pull: Pull) -> None:
        assert pull.lines[0] == (
            "The login is needed again: Google refused to renew it. Run punch login."
        )


class TestARenewalThatFailsForAnotherReason:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(
            files={_CLIENT_PATH: _CLIENT_TEXT, _TOKEN_PATH: _EXPIRED},
            renewal=HttpError(500, "boom"),
        )

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_the_token_is_kept(self, pull: Pull) -> None:
        assert pull.removed == []

    def test_the_line_gives_the_error(self, pull: Pull) -> None:
        assert pull.lines == ["The renewal of the login failed: HTTP 500: boom"]


def test_no_secret_and_no_word_of_a_note_is_given_to_the_console() -> None:
    pull = Pull(
        files={_CLIENT_PATH: _CLIENT_TEXT, _TOKEN_PATH: _EXPIRED},
        renewal=HttpError(400, '{"error": "invalid_grant"}', error_name="invalid_grant"),
    )
    text ="\n".join([*pull.lines, *Pull().lines])
    assert not any(word in text for word in ("SECRET-CLIENT", "ACCESS", "REFRESH", _NOTE))
