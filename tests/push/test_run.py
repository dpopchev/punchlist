"""The run of the push over fakes: what it reads, what it prints and the status it ends with.

Every effect is a fake over invented data, so no test reaches Google; the run is given no way to
save the store and none to write to Google.
"""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from punchlist.demo import demo_store
from punchlist.http_json import HttpError
from punchlist.overview import STORE_NOT_READ
from punchlist.push import NEVER_PULLED, NO_LOGIN, NOT_SENT, push_refusal, run
from punchlist.status import NO_CHANGE
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_to_text,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import REFUSAL_CAUSES, Token, token_from_text, token_to_text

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
            "client_secret": "secret-1",
            "auth_uri": "https://accounts.example/auth",
            "token_uri": "https://oauth.example/token",
        }
    }
)
_FRESH = Token("access-1", "refresh-1", _NOW + 60)
_EXPIRED = Token("access-1", "refresh-1", _NOW - 60)
_LISTS_URL = f"{_API}/users/@me/lists"


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_TASKS = (_task("a", "Alpha", "1"), _task("b", "Bravo", "2"))
_GOOGLE = Store((StoredList(TaskList("l1", "One", ""), _TASKS),))
_PULLED = pulled_store(Store(), _GOOGLE)
_CHANGED = with_toggled_task(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0, 1)
_LINES = ["~ Alpha now (One)", "~ Bravo (One)"]


def _pages(tasks: tuple[Task, ...] = _TASKS) -> dict[str, dict[str, object]]:
    """The answers of Google by the address before its query."""
    return {
        _LISTS_URL: {"items": [{"id": "l1", "title": "One"}]},
        f"{_API}/lists/l1/tasks": {"items": [task_to_json(task) for task in tasks]},
    }


class Push:
    """One run of the push over fakes: the files, the pages of Google, and what was asked."""

    def __init__(
        self,
        held: str | None = store_to_text(_CHANGED),
        *,
        dry_run: bool = True,
        token: Token | str | None = _FRESH,
        client: str | None = _CLIENT_TEXT,
        pages: Mapping[str, dict[str, object] | HttpError] | None = None,
        renewal: dict[str, object] | HttpError | None = None,
    ) -> None:
        self.files: dict[Path, str] = {}
        if token is not None:
            self.files[_TOKEN_PATH] = token if isinstance(token, str) else token_to_text(token)
        if client is not None:
            self.files[_CLIENT_PATH] = client
        if held is not None:
            self.files[_STORE_PATH] = held
        self.pages = _pages() if pages is None else pages
        self.renewal = renewal
        self.lines: list[str] = []
        self.requests: list[str] = []
        self.bearers: list[str] = []
        self.posts: list[str] = []
        self.status = run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            write_token=self._write_text,
            remove_token=self._remove_text,
            now=lambda: _NOW,
            out=self.lines.append,
            dry_run=dry_run,
        )

    def _read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def _write_text(self, path: Path, text: str) -> None:
        self.files[path] = text

    def _remove_text(self, path: Path) -> None:
        self.files.pop(path, None)

    def _post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posts.append(url)
        if isinstance(self.renewal, HttpError):
            raise self.renewal
        return self.renewal or {}

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        address = url.partition("?")[0]
        self.requests.append(address)
        self.bearers.append(bearer)
        answer = self.pages.get(address)
        if answer is None:
            raise HttpError(404, "no such page")
        if isinstance(answer, HttpError):
            raise answer
        return dict(answer)


class TestPushRefusal:
    def test_google_as_the_last_pull_stored_it_gives_none(self) -> None:
        assert push_refusal(_CHANGED, _GOOGLE) is None

    def test_one_change_at_google_gives_the_line_in_the_singular(self) -> None:
        google = Store((StoredList(TaskList("l1", "Two", ""), _TASKS),))
        assert push_refusal(_CHANGED, google) == (
            "Nothing pushed: Google holds 1 change not yet pulled. Run punch pull first."
        )

    def test_two_changes_at_google_give_the_line_in_the_plural(self) -> None:
        google = Store((StoredList(TaskList("l1", "Two", ""), _TASKS[:1]),))
        assert push_refusal(_CHANGED, google) == (
            "Nothing pushed: Google holds 2 changes not yet pulled. Run punch pull first."
        )


class TestADryRunWhileGoogleHoldsWhatTheLastPullStored:
    @pytest.fixture
    def push(self) -> Push:
        return Push()

    def test_it_prints_the_lines_of_punch_status(self, push: Push) -> None:
        assert push.lines == _LINES

    def test_the_status_is_zero(self, push: Push) -> None:
        assert push.status == 0

    def test_it_reads_the_task_lists_and_the_tasks_of_google(self, push: Push) -> None:
        assert push.requests == [_LISTS_URL, f"{_API}/lists/l1/tasks"]

    def test_it_reads_them_with_the_access_part_of_the_token(self, push: Push) -> None:
        assert set(push.bearers) == {"access-1"}

    def test_it_renews_no_token(self, push: Push) -> None:
        assert push.posts == []

    def test_the_store_file_is_as_it_was(self, push: Push) -> None:
        assert push.files[_STORE_PATH] == store_to_text(_CHANGED)


class TestAPushWhileSendingIsNotBuilt:
    @pytest.fixture
    def push(self) -> Push:
        return Push(dry_run=False)

    def test_it_prints_the_lines_and_then_that_nothing_was_pushed(self, push: Push) -> None:
        assert push.lines == [*_LINES, NOT_SENT]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1


class TestWhileGoogleHoldsAChangeNotYetPulled:
    @pytest.fixture(params=[True, False], ids=["a dry run", "a push"])
    def push(self, request: pytest.FixtureRequest) -> Push:
        retitled = (replace(_TASKS[0], title="Alpha at Google"), _TASKS[1])
        return Push(dry_run=request.param, pages=_pages(retitled))

    def test_it_prints_the_one_line_of_the_refusal(self, push: Push) -> None:
        assert push.lines == [
            "Nothing pushed: Google holds 1 change not yet pulled. Run punch pull first."
        ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1


class TestWithNoStoredToken:
    @pytest.fixture
    def push(self) -> Push:
        return Push(token=None)

    def test_it_says_to_run_punch_login(self, push: Push) -> None:
        assert push.lines == [NO_LOGIN]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_reads_nothing_of_google(self, push: Push) -> None:
        assert push.requests == []


class TestWithAStoredTokenThatIsNoToken:
    def test_it_says_to_run_punch_login(self) -> None:
        assert Push(token="not a token").lines == [NO_LOGIN]


class TestWithTheClientFileMissing:
    @pytest.fixture
    def push(self) -> Push:
        return Push(client=None)

    def test_it_says_the_client_file_is_missing(self, push: Push) -> None:
        assert push.lines[0].startswith("The client file is missing or unusable: client.json.")

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1


class TestAStoreThatCannotBeRead:
    @pytest.fixture
    def push(self) -> Push:
        return Push("not a store")

    def test_it_gives_the_line_of_an_unread_store(self, push: Push) -> None:
        assert push.lines == [STORE_NOT_READ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1


class TestAStoreNeverPulled:
    @pytest.fixture(params=["the demo", "no store file"])
    def push(self, request: pytest.FixtureRequest) -> Push:
        return Push(store_to_text(demo_store()) if request.param == "the demo" else None)

    def test_it_says_in_one_line_to_pull_first(self, push: Push) -> None:
        assert push.lines == [NEVER_PULLED]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_reads_nothing_of_google(self, push: Push) -> None:
        assert push.requests == []


class TestAStoreWithNoChange:
    @pytest.fixture(params=[True, False], ids=["a dry run", "a push"])
    def push(self, request: pytest.FixtureRequest) -> Push:
        return Push(store_to_text(_PULLED), dry_run=request.param)

    def test_it_prints_the_line_of_punch_status(self, push: Push) -> None:
        assert push.lines == [NO_CHANGE]

    def test_the_status_is_zero(self, push: Push) -> None:
        assert push.status == 0

    def test_it_reads_nothing_of_google(self, push: Push) -> None:
        assert push.requests == []


class TestAnExpiredToken:
    @pytest.fixture
    def push(self) -> Push:
        renewed = {"access_token": "access-2", "expires_in": 3600}
        return Push(token=_EXPIRED, renewal=renewed)

    def test_it_is_renewed_at_the_address_of_the_client(self, push: Push) -> None:
        assert push.posts == ["https://oauth.example/token"]

    def test_google_is_read_with_the_renewed_access_part(self, push: Push) -> None:
        assert set(push.bearers) == {"access-2"}

    def test_the_renewed_token_is_stored(self, push: Push) -> None:
        assert token_from_text(push.files[_TOKEN_PATH]).access_token == "access-2"


class TestARenewalGoogleRefuses:
    @pytest.fixture
    def push(self) -> Push:
        return Push(token=_EXPIRED, renewal=HttpError(400, "invalid_grant"))

    def test_it_says_the_login_is_needed_again_with_the_causes(self, push: Push) -> None:
        assert push.lines == [
            "The login is needed again: Google refused to renew it. Run punch login.",
            *REFUSAL_CAUSES,
        ]

    def test_it_reads_nothing_of_google(self, push: Push) -> None:
        assert push.requests == []


class TestARenewalThatFails:
    def test_it_says_the_renewal_failed(self) -> None:
        push = Push(token=_EXPIRED, renewal=HttpError(503, "unavailable"))
        assert push.lines == ["The renewal of the login failed: HTTP 503: unavailable"]


class TestAReadOfGoogleThatFails:
    @pytest.fixture
    def push(self) -> Push:
        pages = {**_pages(), f"{_API}/lists/l1/tasks": HttpError(500, "boom")}
        return Push(pages=pages)

    def test_it_says_in_one_line_that_google_could_not_be_read(self, push: Push) -> None:
        assert push.lines == [
            "Nothing pushed: the task lists and tasks of Google could not be read: HTTP 500: boom."
        ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1


class TestAnAnswerOfGoogleThatCannotBeRead:
    def test_it_says_in_one_line_that_the_answer_could_not_be_read(self) -> None:
        pages = {**_pages(), f"{_API}/lists/l1/tasks": {"items": [{"title": "no id"}]}}
        assert Push(pages=pages).lines == [
            "Nothing pushed: the answer of Google could not be read: the task has no id."
        ]
