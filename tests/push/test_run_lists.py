"""The run of the push over fakes for the task lists changed here: what it sends for a task list
made here with its tasks, renamed and deleted, what the store takes of the answers, what it prints,
and the deletion of the default task list it refuses before it sends anything.

Every effect is a fake over invented data, so no test reaches Google: the reading answers the task
lists and tasks it holds and the default task list by its id, and the sending answers a POST to
the task lists with a task list of the id `g-list-N`, a PATCH of a task list with it changed by
the body, a POST to the tasks with a task of the id `made-N`, N counted from 1, and a DELETE with
no answer.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from punchlist.http_json import HttpError, WriteMethod
from punchlist.push import run
from punchlist.store import (
    Change,
    Store,
    StoredList,
    local_change_count,
    local_changes,
    pulled_store,
    store_to_text,
    with_added_list,
    with_added_task,
    with_indented_task,
    with_removed_list,
    with_retitled_list,
)
from punchlist.task import Mark, Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList, task_list_to_json
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_API = "http://api.example/tasks/v1"
_LISTS = f"{_API}/users/@me/lists"
_DEFAULT = f"{_LISTS}/@default"
_NOW = 1000.0
_SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"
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


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_GOOGLE = Store(
    (
        StoredList(TaskList("l1", "Errands", ""), (_task("a", "Alpha", "10"),)),
        StoredList(TaskList("l2", "Later", ""), (_task("b", "Bravo", "10"),)),
        StoredList(
            TaskList("l3", "Old", ""), (_task("c", "Charlie", "10"), _task("d", "Delta", "20"))
        ),
    )
)
_PULLED = pulled_store(Store(), _GOOGLE)


def _fresh(store: Store = _PULLED) -> Store:
    """The store with the task list Fresh made below Errands, holding Golf and its subtask Hotel,
    each made the way the view makes it."""
    store = with_added_list(store, 0, title="Fresh", list_id="local-fresh", below=True)
    store = with_added_task(store, 1, 0, title="Golf", task_id="local-golf", below=True)
    store = with_added_task(store, 1, 0, title="Hotel", task_id="local-hotel", below=True)
    return with_indented_task(store, 1, 1)


@dataclass(frozen=True)
class Sent:
    """One request that writes, as the fake of the sending was given it."""

    method: WriteMethod
    url: str
    body: Mapping[str, object]


class Push:
    """One run of a push over fakes.

    The reading answers the task lists and tasks of `google` and, for `@default`, the task list
    of the id `default`, or raises `default_error`. The sending answers as the module says; the
    write numbered `failing_write`, counted from 1, raises HttpError 500, a DELETE raises
    HttpError `delete_status` when that is given, and `list_answer` given is answered to a POST to
    the task lists or a PATCH of one as it is. The saving keeps each store, or raises `save_error`.
    """

    def __init__(
        self,
        store: Store,
        *,
        google: Store = _GOOGLE,
        default: str = "l1",
        default_error: HttpError | None = None,
        failing_write: int | None = None,
        delete_status: int | None = None,
        list_answer: dict[str, object] | None = None,
        save_error: Exception | None = None,
        dry_run: bool = False,
    ) -> None:
        self.files = {
            Path("token.json"): token_to_text(Token("access-1", "refresh-1", _NOW + 60)),
            Path("client.json"): _CLIENT_TEXT,
            Path("store.json"): store_to_text(store),
        }
        self.google = google
        self.default = default
        self.default_error = default_error
        self.failing_write = failing_write
        self.delete_status = delete_status
        self.list_answer = list_answer
        self.save_error = save_error
        self.lines: list[str] = []
        self.read: list[str] = []
        self.sent: list[Sent] = []
        self.saved: list[Store] = []
        self.status = run(
            client_path=Path("client.json"),
            token_path=Path("token.json"),
            store_path=Path("store.json"),
            api_url=_API,
            read_text=self.files.__getitem__,
            post_form=lambda url, data: {},
            get_json=self._get_json,
            send_json=self._send_json,
            write_token=lambda path, text: None,
            remove_token=lambda path: None,
            save=self._save,
            now=lambda: _NOW,
            out=self.lines.append,
            dry_run=dry_run,
        )

    @property
    def last_store(self) -> Store:
        """The store as it was saved last."""
        return self.saved[-1]

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        address = url.partition("?")[0]
        self.read.append(address)
        if address == _DEFAULT:
            if self.default_error is not None:
                raise self.default_error
            return {"id": self.default, "title": "Errands"}
        if address == _LISTS:
            return {"items": [task_list_to_json(stored.task_list) for stored in self.google.lists]}
        list_id = address.split("/")[-2]
        held = next(stored for stored in self.google.lists if stored.task_list.id == list_id)
        return {"items": [task_to_json(task) for task in held.tasks]}

    def _send_json(
        self, method: WriteMethod, url: str, bearer: str, body: Mapping[str, object]
    ) -> dict[str, object]:
        self.sent.append(Sent(method, url, body))
        if len(self.sent) == self.failing_write:
            raise HttpError(500, "Backend Error")
        address = url.partition("?")[0]
        if method is WriteMethod.DELETE:
            if self.delete_status is not None:
                raise HttpError(self.delete_status, "gone")
            return {}
        if address == _LISTS or address.startswith(f"{_LISTS}/"):
            if self.list_answer is not None:
                return self.list_answer
            count = len([sent for sent in self.sent if sent.url == _LISTS])
            patched = method is WriteMethod.PATCH
            list_id = address.rpartition("/")[2] if patched else f"g-list-{count}"
            return {"id": list_id, "title": body["title"], "updated": _SET_AT_GOOGLE}
        count = len([sent for sent in self.sent if sent.url.partition("?")[0].endswith("/tasks")])
        parent = parse_qs(urlparse(url).query).get("parent", [None])[0]
        made = _task(f"made-{count}", str(body["title"]), f"P-{count}", parent)
        return task_to_json(replace(made, updated=_SET_AT_GOOGLE))

    def _save(self, store: Store) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.saved.append(store)


class TestATaskListMadeHereWithItsTasks:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_fresh())

    def test_it_prints_the_lines_of_the_status_and_the_count_sent(self, push: Push) -> None:
        assert push.lines == [
            "+ Fresh (task list)",
            "+ Golf (Fresh)",
            "+ Hotel (Fresh)",
            "Sent 3 changes to Google.",
        ]

    def test_the_status_is_zero(self, push: Push) -> None:
        assert push.status == 0

    def test_it_makes_the_task_list_with_its_title_alone_then_its_tasks_in_it(
        self, push: Push
    ) -> None:
        assert push.sent == [
            Sent(WriteMethod.POST, _LISTS, {"title": "Fresh"}),
            Sent(WriteMethod.POST, f"{_API}/lists/g-list-1/tasks", {"title": "Golf"}),
            Sent(
                WriteMethod.POST, f"{_API}/lists/g-list-1/tasks?parent=made-1", {"title": "Hotel"}
            ),
        ]

    def test_the_store_holds_the_task_list_by_the_id_google_made_in_its_place(
        self, push: Push
    ) -> None:
        assert [stored.task_list.id for stored in push.last_store.lists] == [
            "l1",
            "g-list-1",
            "l2",
            "l3",
        ]

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0

    def test_the_store_is_saved_after_each_request(self, push: Push) -> None:
        assert len(push.saved) == 3

    def test_it_reads_no_default_task_list(self, push: Push) -> None:
        assert _DEFAULT not in push.read


class TestAPushStoppedInATaskListMadeHere:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_fresh(), failing_write=2)

    def test_it_says_in_one_line_what_was_sent_and_what_was_not(self, push: Push) -> None:
        assert push.lines[-1] == (
            "Push stopped: 1 change sent, 2 not sent, the first of them + Golf (Fresh): "
            "HTTP 500: Backend Error. Run punch push again to send the rest."
        )

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_the_store_keeps_the_task_list_made_and_its_tasks_as_added(self, push: Push) -> None:
        assert local_changes(push.last_store) == (
            Change(Mark.ADDED, "Golf", "Fresh"),
            Change(Mark.ADDED, "Hotel", "Fresh"),
        )

    def test_a_push_run_again_sends_the_tasks_alone_in_the_task_list_google_made(
        self, push: Push
    ) -> None:
        made = StoredList(TaskList("g-list-1", "Fresh", ""), ())
        again = Push(push.last_store, google=replace(_GOOGLE, lists=(*_GOOGLE.lists, made)))
        assert [(sent.method, sent.url) for sent in again.sent] == [
            (WriteMethod.POST, f"{_API}/lists/g-list-1/tasks"),
            (WriteMethod.POST, f"{_API}/lists/g-list-1/tasks?parent=made-1"),
        ]


class TestAnAnswerToTheInsertOfATaskList:
    def test_one_that_holds_no_id_stops_the_push_and_sends_nothing_more(self) -> None:
        push = Push(_fresh(), list_answer={"title": "Fresh"})
        assert (push.lines[-1], len(push.sent), push.status) == (
            "Push stopped: 0 changes sent, 3 not sent, the first of them + Fresh (task list): "
            "the answer of Google could not be read: the task list has no id. "
            "Run punch push again to send the rest.",
            1,
            1,
        )

    def test_one_of_a_task_list_the_store_holds_stops_the_push(self) -> None:
        push = Push(_fresh(), list_answer={"id": "l2", "title": "Fresh"})
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 3 not sent, the first of them + Fresh (task list): "
            "the answer of Google could not be read: the answer is of a task list the store holds "
            "already. Run punch push again to send the rest."
        )


class TestAStoreThatCannotBeSavedAfterATaskListMade:
    def test_it_says_google_took_it_and_the_next_push_asks_for_a_pull(self) -> None:
        push = Push(_fresh(), save_error=OSError("disk full"))
        assert push.lines[-1] == (
            "Push stopped: 1 change sent, 2 not sent; Google took + Fresh (task list), but the "
            "store could not be written: disk full. The next push will ask for a pull first."
        )


class TestATaskListRenamedHere:
    @pytest.fixture
    def push(self) -> Push:
        return Push(with_retitled_list(_PULLED, 1, "Later on"))

    def test_it_prints_the_line_of_the_status_and_the_count_sent(self, push: Push) -> None:
        assert push.lines == ["~ Later on (task list)", "Sent 1 change to Google."]

    def test_it_patches_the_task_list_with_its_title_alone(self, push: Push) -> None:
        assert push.sent == [Sent(WriteMethod.PATCH, f"{_LISTS}/l2", {"title": "Later on"})]

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0

    def test_an_answer_of_another_task_list_stops_the_push(self) -> None:
        push = Push(with_retitled_list(_PULLED, 1, "Later on"), list_answer={"id": "l9"})
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them ~ Later on (task list): "
            "the answer of Google could not be read: the answer is of another task list. "
            "Run punch push again to send the rest."
        )


class TestATaskListDeletedHere:
    @pytest.fixture
    def push(self) -> Push:
        return Push(with_removed_list(_PULLED, 2))

    def test_it_prints_the_lines_of_the_status_and_one_change_sent(self, push: Push) -> None:
        assert push.lines == [
            "- Old (task list)",
            "- Charlie (Old)",
            "- Delta (Old)",
            "Sent 1 change to Google.",
        ]

    def test_it_sends_one_delete_of_the_task_list(self, push: Push) -> None:
        assert push.sent == [Sent(WriteMethod.DELETE, f"{_LISTS}/l3", {})]

    def test_it_reads_the_default_task_list(self, push: Push) -> None:
        assert _DEFAULT in push.read

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0

    @pytest.mark.parametrize("status", [404, 410])
    def test_a_task_list_google_says_is_gone_is_taken_as_deleted(self, status: int) -> None:
        push = Push(with_removed_list(_PULLED, 2), delete_status=status)
        assert local_change_count(push.last_store) == 0

    def test_another_failure_stops_the_push_in_one_line(self) -> None:
        push = Push(with_removed_list(_PULLED, 2), delete_status=500)
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them - Old (task list): "
            "HTTP 500: gone. Run punch push again to send the rest."
        )

    def test_another_failure_saves_nothing_so_it_stays_removed(self) -> None:
        push = Push(with_removed_list(_PULLED, 2), delete_status=500)
        assert (push.status, push.saved) == (1, [])


class TestTheDefaultTaskListDeletedHere:
    @pytest.fixture
    def push(self) -> Push:
        return Push(with_removed_list(with_retitled_list(_PULLED, 1, "Later on"), 0))

    def test_it_prints_the_lines_and_the_one_line_that_refuses_it(self, push: Push) -> None:
        assert push.lines == [
            "~ Later on (task list)",
            "- Errands (task list)",
            "- Alpha (Errands)",
            "Nothing pushed: the default task list of Google cannot be deleted: "
            "Errands (task list).",
        ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_sends_nothing(self, push: Push) -> None:
        assert push.sent == []

    def test_it_saves_nothing(self, push: Push) -> None:
        assert push.saved == []

    def test_a_dry_run_prints_the_lines_alone_and_ends_with_zero(self) -> None:
        push = Push(with_removed_list(_PULLED, 0), dry_run=True)
        assert (push.lines, push.status) == (["- Errands (task list)", "- Alpha (Errands)"], 0)

    def test_a_dry_run_reads_no_default_task_list(self) -> None:
        push = Push(with_removed_list(_PULLED, 0), dry_run=True)
        assert _DEFAULT not in push.read


class TestAReadOfTheDefaultTaskListThatFails:
    def test_it_says_so_in_one_line_and_sends_nothing(self) -> None:
        push = Push(with_removed_list(_PULLED, 2), default_error=HttpError(500, "Backend Error"))
        assert (push.lines[-1], push.sent, push.status) == (
            "Nothing pushed: the task lists and tasks of Google could not be read: "
            "HTTP 500: Backend Error.",
            [],
            1,
        )

    def test_an_answer_with_no_task_list_says_so_in_one_line(self) -> None:
        push = Push(with_removed_list(_PULLED, 2), default="")
        assert (push.lines[-1], push.sent, push.status) == (
            "Nothing pushed: the answer of Google could not be read: the task list has no id.",
            [],
            1,
        )
