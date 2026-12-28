"""The run of the push over fakes: what it reads, what it sends, what it saves, what it prints and
the status it ends with.

Every effect is a fake over invented data, so no test reaches Google: the sending answers the
task it is sent changed by the body, as Google answers a PATCH, and the saving keeps each store
it is given.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from punchlist.demo import demo_store
from punchlist.http_json import HttpError, WriteMethod
from punchlist.overview import STORE_NOT_READ
from punchlist.push import NEVER_PULLED, NO_LOGIN, push_refusal, run
from punchlist.status import NO_CHANGE
from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_to_text,
    with_retitled_list,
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


_SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


@dataclass(frozen=True)
class Sent:
    """One request that writes, as the fake of the sending was given it."""

    method: WriteMethod
    url: str
    bearer: str
    body: Mapping[str, object]


class Push:
    """One run of the push over fakes: the files, the pages of Google, and what was asked, sent
    and saved.

    The sending answers the task of the address, as the pages hold it, changed by the body, with
    the completed time `_SET_AT_GOOGLE` for a task marked completed; the write numbered
    `failing_write`, counted from 1, raises HttpError 500, and `answer` given is answered as it is.
    The saving keeps each store, or raises `save_error`.
    """

    def __init__(
        self,
        held: str | None = store_to_text(_CHANGED),
        *,
        dry_run: bool = True,
        token: Token | str | None = _FRESH,
        client: str | None = _CLIENT_TEXT,
        pages: Mapping[str, dict[str, object] | HttpError] | None = None,
        renewal: dict[str, object] | HttpError | None = None,
        failing_write: int | None = None,
        answer: dict[str, object] | None = None,
        save_error: Exception | None = None,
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
        self.failing_write = failing_write
        self.answer = answer
        self.save_error = save_error
        self.lines: list[str] = []
        self.requests: list[str] = []
        self.bearers: list[str] = []
        self.posts: list[str] = []
        self.sent: list[Sent] = []
        self.saved: list[Store] = []
        self.status = run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            send_json=self._send_json,
            write_token=self._write_text,
            remove_token=self._remove_text,
            save=self._save,
            now=lambda: _NOW,
            out=self.lines.append,
            dry_run=dry_run,
        )

    def _send_json(
        self, method: WriteMethod, url: str, bearer: str, body: Mapping[str, object]
    ) -> dict[str, object]:
        self.sent.append(Sent(method, url, bearer, body))
        if len(self.sent) == self.failing_write:
            raise HttpError(500, "Backend Error")
        if self.answer is not None:
            return self.answer
        task_id = url.rpartition("/")[2]
        task = next(task for task in _TASKS if task.id == task_id)
        answered = {**task_to_json(task), **body}
        if answered["status"] == "completed" and answered["completed"] is None:
            answered["completed"] = _SET_AT_GOOGLE
        return answered

    def _save(self, store: Store) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.saved.append(store)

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


class TestADryRunSendsNothing:
    @pytest.fixture
    def push(self) -> Push:
        return Push()

    def test_it_sends_no_request_that_writes(self, push: Push) -> None:
        assert push.sent == []

    def test_it_saves_no_store(self, push: Push) -> None:
        assert push.saved == []


class TestAPushOfTasksChangedHere:
    @pytest.fixture
    def push(self) -> Push:
        return Push(dry_run=False)

    def test_it_prints_the_lines_and_then_how_many_changes_it_sent(self, push: Push) -> None:
        assert push.lines == [*_LINES, "Sent 2 changes to Google."]

    def test_the_status_is_zero(self, push: Push) -> None:
        assert push.status == 0

    def test_it_sends_each_task_to_its_address_in_turn(self, push: Push) -> None:
        assert [sent.url for sent in push.sent] == [
            f"{_API}/lists/l1/tasks/a",
            f"{_API}/lists/l1/tasks/b",
        ]

    def test_each_is_a_patch(self, push: Push) -> None:
        assert {sent.method for sent in push.sent} == {WriteMethod.PATCH}

    def test_each_is_sent_with_the_access_part_of_the_token(self, push: Push) -> None:
        assert {sent.bearer for sent in push.sent} == {"access-1"}

    def test_each_body_holds_what_changed_here(self, push: Push) -> None:
        assert [dict(sent.body) for sent in push.sent] == [
            {"title": "Alpha now"},
            {"status": "completed"},
        ]

    def test_the_store_is_saved_after_each_task_sent(self, push: Push) -> None:
        assert [local_change_count(store) for store in push.saved] == [1, 0]

    def test_the_store_keeps_the_completed_time_google_set(self, push: Push) -> None:
        assert push.saved[-1].lists[0].tasks[1].completed == _SET_AT_GOOGLE


class TestAPushThatFailsAtTheSecondWrite:
    @pytest.fixture
    def push(self) -> Push:
        return Push(dry_run=False, failing_write=2)

    def test_it_says_in_one_line_what_was_sent_and_what_was_not(self, push: Push) -> None:
        assert push.lines == [
            *_LINES,
            "Push stopped: 1 change sent, 1 not sent, the first of them ~ Bravo (One): "
            "HTTP 500: Backend Error. Run punch push again to send the rest.",
        ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_the_store_saved_holds_the_change_sent_as_sent(self, push: Push) -> None:
        assert [local_change_count(store) for store in push.saved] == [1]


class TestAnAnswerThatHoldsNoTask:
    @pytest.fixture
    def push(self) -> Push:
        return Push(dry_run=False, answer={})

    def test_it_stops_at_the_first_with_the_cause(self, push: Push) -> None:
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 2 not sent, the first of them ~ Alpha now (One): "
            "the answer of Google could not be read: the task has no id. "
            "Run punch push again to send the rest."
        )

    def test_it_saves_no_store(self, push: Push) -> None:
        assert push.saved == []


class TestAnAnswerOfAnotherTask:
    def test_it_stops_at_the_first_with_the_cause(self) -> None:
        push = Push(dry_run=False, answer=task_to_json(_task("z", "Zulu", "9")))
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 2 not sent, the first of them ~ Alpha now (One): "
            "the answer of Google could not be read: the answer is of another task. "
            "Run punch push again to send the rest."
        )


class TestAStoreThatCannotBeSavedAfterASend:
    @pytest.fixture
    def push(self) -> Push:
        return Push(dry_run=False, save_error=OSError("disk full"))

    def test_it_says_google_took_the_change_and_the_next_push_asks_for_a_pull(
        self, push: Push
    ) -> None:
        assert push.lines == [
            *_LINES,
            "Push stopped: 1 change sent, 1 not sent; Google took ~ Alpha now (One), but the "
            "store could not be written: disk full. The next push will ask for a pull first.",
        ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_sends_nothing_more(self, push: Push) -> None:
        assert len(push.sent) == 1


class TestAStoreThatHoldsAKindNotBuiltYet:
    @pytest.fixture
    def push(self) -> Push:
        renamed = with_retitled_list(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0, "One now")
        return Push(store_to_text(renamed), dry_run=False)

    def test_it_prints_the_lines_and_the_kind_not_built_yet(self, push: Push) -> None:
        assert push.lines == [
            "~ One now (task list)",
            "~ Alpha now (One now)",
            "Nothing pushed: sending a task list renamed is not built yet.",
        ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_sends_nothing(self, push: Push) -> None:
        assert push.sent == []

    def test_it_saves_nothing(self, push: Push) -> None:
        assert push.saved == []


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

    def test_it_sends_nothing(self, push: Push) -> None:
        assert push.sent == []

    def test_it_saves_nothing(self, push: Push) -> None:
        assert push.saved == []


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
