"""The run of the push over fakes for the tasks added here and the tasks deleted here: what it
sends, in which order, with which parent and previous sibling, what the store takes of the answers
and what it prints.

Every effect is a fake over invented data, so no test reaches Google: the sending answers a POST
with a task of the id `made-N`, N counted from 1, and a DELETE with no answer.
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
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_to_text,
    with_added_task,
    with_removed_task,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_API = "http://api.example/tasks/v1"
_NOW = 1000.0
_LISTS = f"{_API}/lists/l1/tasks"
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
_MADE_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30"))
_WITH_SUBTASKS = (
    _task("a", "Alpha", "10"),
    _task("s1", "Sub one", "10", "a"),
    _task("s2", "Sub two", "20", "a"),
    _task("b", "Bravo", "20"),
)


def _pulled(tasks: tuple[Task, ...] = _TASKS) -> Store:
    """The store as a pull leaves it: one task list holding the tasks and their base."""
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), tasks),)))


@dataclass(frozen=True)
class Sent:
    """One request that writes, as the fake of the sending was given it."""

    method: WriteMethod
    url: str
    body: Mapping[str, object]


class Push:
    """One run of a push over fakes.

    The sending answers a POST with the body made a task of the id `made-N` with the position
    `P-N`; the request numbered `failing_write`, counted from 1, raises HttpError 500, a DELETE
    raises HttpError `delete_status` when that is given, and `answer` given is answered to a POST
    as it is. The saving keeps each store, or raises `save_error`.
    """

    def __init__(
        self,
        store: Store,
        *,
        google: tuple[Task, ...] = _TASKS,
        failing_write: int | None = None,
        delete_status: int | None = None,
        answer: dict[str, object] | None = None,
        save_error: Exception | None = None,
    ) -> None:
        token = token_to_text(Token("access-1", "refresh-1", _NOW + 60))
        self.files = {
            Path("token.json"): token,
            Path("client.json"): _CLIENT_TEXT,
            Path("store.json"): store_to_text(store),
        }
        self.google = google
        self.failing_write = failing_write
        self.delete_status = delete_status
        self.answer = answer
        self.save_error = save_error
        self.lines: list[str] = []
        self.sent: list[Sent] = []
        self.saved: list[Store] = []
        self.status = run(
            client_path=Path("client.json"),
            token_path=Path("token.json"),
            store_path=Path("store.json"),
            api_url=_API,
            read_text=self._read_text,
            post_form=lambda url, data: {},
            get_json=self._get_json,
            send_json=self._send_json,
            write_token=lambda path, text: None,
            remove_token=lambda path: None,
            save=self._save,
            now=lambda: _NOW,
            out=self.lines.append,
            dry_run=False,
        )

    @property
    def last_store(self) -> Store:
        """The store as it was saved last."""
        return self.saved[-1]

    def _send_json(
        self, method: WriteMethod, url: str, bearer: str, body: Mapping[str, object]
    ) -> dict[str, object]:
        self.sent.append(Sent(method, url, body))
        if len(self.sent) == self.failing_write:
            raise HttpError(500, "Backend Error")
        if method is WriteMethod.DELETE:
            if self.delete_status is not None:
                raise HttpError(self.delete_status, "gone")
            return {}
        if method is WriteMethod.PATCH:
            held = next(task for task in self.google if task.id == url.rpartition("/")[2])
            return {**task_to_json(held), **body}
        if self.answer is not None:
            return self.answer
        count = len([sent for sent in self.sent if sent.method is WriteMethod.POST])
        parent = parse_qs(urlparse(url).query).get("parent", [None])[0]
        made = replace(
            _task(f"made-{count}", str(body["title"]), f"P-{count}", parent),
            updated=_MADE_AT_GOOGLE,
        )
        return task_to_json(made)

    def _save(self, store: Store) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.saved.append(store)

    def _read_text(self, path: Path) -> str:
        return self.files[path]

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        address = url.partition("?")[0]
        if address == f"{_API}/users/@me/lists":
            return {"items": [{"id": "l1", "title": "One"}]}
        return {"items": [task_to_json(task) for task in self.google]}


def _added(store: Store, row: int, title: str, task_id: str, *, below: bool = True) -> Store:
    """The store with a task of that title and id added beside the row of the task list."""
    return with_added_task(store, 0, row, title=title, task_id=task_id, below=below)


class TestATaskAddedHere:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_added(_pulled(), 1, "Golf", "local-golf"))

    def test_it_prints_the_line_of_the_status_and_the_count_sent(self, push: Push) -> None:
        assert push.lines == ["+ Golf (One)", "Sent 1 change to Google."]

    def test_the_status_is_zero(self, push: Push) -> None:
        assert push.status == 0

    def test_it_posts_to_the_tasks_of_the_task_list_after_the_sibling_above_it(
        self, push: Push
    ) -> None:
        assert push.sent == [Sent(WriteMethod.POST, f"{_LISTS}?previous=b", {"title": "Golf"})]

    def test_the_store_holds_the_task_as_google_made_it(self, push: Push) -> None:
        assert [task.id for task in push.last_store.lists[0].tasks] == ["a", "b", "c", "made-1"]

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0


class TestATaskAddedAtTheTop:
    def test_it_is_posted_with_no_previous_and_no_parent(self) -> None:
        push = Push(_added(_pulled(), 0, "Golf", "local-golf", below=False))
        assert [sent.url for sent in push.sent] == [_LISTS]


class TestTasksAddedOneAfterTheOther:
    @pytest.fixture
    def push(self) -> Push:
        store = _added(_pulled(), 0, "Golf", "local-golf")
        return Push(_added(store, 1, "Hotel", "local-hotel"))

    def test_the_second_follows_the_task_google_made_for_the_first(self, push: Push) -> None:
        assert [sent.url for sent in push.sent] == [
            f"{_LISTS}?previous=a",
            f"{_LISTS}?previous=made-1",
        ]

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0

    def test_it_prints_the_count_in_the_plural(self, push: Push) -> None:
        assert push.lines[-1] == "Sent 2 changes to Google."


class TestASubtaskAddedUnderATaskAddedHere:
    @pytest.fixture
    def push(self) -> Push:
        store = _added(_pulled(), 0, "Golf", "local-golf")
        child = _task("local-hotel", "Hotel", "5", "local-golf")
        listed = replace(store.lists[0], tasks=(*store.lists[0].tasks, child))
        return Push(replace(store, lists=(listed,)))

    def test_the_subtask_is_posted_under_the_id_google_made_for_its_parent(
        self, push: Push
    ) -> None:
        assert [sent.url for sent in push.sent] == [
            f"{_LISTS}?previous=a",
            f"{_LISTS}?parent=made-1",
        ]

    def test_the_store_holds_the_subtask_under_that_parent(self, push: Push) -> None:
        assert push.last_store.lists[0].tasks[-1].parent == "made-1"

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0


class TestATaskDeletedHere:
    @pytest.fixture
    def push(self) -> Push:
        return Push(with_removed_task(_pulled(), 0, 1))

    def test_it_prints_the_line_of_the_status_and_the_count_sent(self, push: Push) -> None:
        assert push.lines == ["- Bravo (One)", "Sent 1 change to Google."]

    def test_it_sends_a_delete_of_the_task_with_no_body_to_send(self, push: Push) -> None:
        assert push.sent == [Sent(WriteMethod.DELETE, f"{_LISTS}/b", {})]

    def test_the_store_holds_no_entry_of_it_and_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0

    def test_the_status_is_zero(self, push: Push) -> None:
        assert push.status == 0


class TestATaskDeletedWithItsSubtasks:
    @pytest.fixture
    def push(self) -> Push:
        return Push(with_removed_task(_pulled(_WITH_SUBTASKS), 0, 0), google=_WITH_SUBTASKS)

    def test_each_task_gets_a_delete_the_subtasks_first(self, push: Push) -> None:
        assert [sent.url for sent in push.sent] == [f"{_LISTS}/s1", f"{_LISTS}/s2", f"{_LISTS}/a"]

    def test_it_prints_the_three_lines_and_the_count(self, push: Push) -> None:
        assert push.lines == [
            "- Alpha (One)",
            "- Sub one (One)",
            "- Sub two (One)",
            "Sent 3 changes to Google.",
        ]

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0


class TestATaskAlreadyGoneAtGoogle:
    @pytest.mark.parametrize("status", [404, 410])
    def test_a_delete_answered_gone_is_a_task_deleted(self, status: int) -> None:
        push = Push(with_removed_task(_pulled(), 0, 1), delete_status=status)
        assert local_change_count(push.last_store) == 0

    @pytest.mark.parametrize("status", [404, 410])
    def test_a_delete_answered_gone_is_counted_as_sent(self, status: int) -> None:
        push = Push(with_removed_task(_pulled(), 0, 1), delete_status=status)
        assert push.lines[-1] == "Sent 1 change to Google."

    def test_a_delete_refused_another_way_stops_the_push(self) -> None:
        push = Push(with_removed_task(_pulled(), 0, 1), delete_status=403)
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them - Bravo (One): "
            "HTTP 403: gone. Run punch push again to send the rest."
        )


class TestADeleteAnswered500:
    @pytest.fixture
    def push(self) -> Push:
        return Push(with_removed_task(_pulled(), 0, 1), delete_status=500)

    def test_it_stops_the_push_with_the_status_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_takes_nothing_from_the_base_and_saves_nothing(self, push: Push) -> None:
        assert push.saved == []

    def test_it_says_which_change_was_not_sent(self, push: Push) -> None:
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them - Bravo (One): "
            "HTTP 500: gone. Run punch push again to send the rest."
        )


class TestAMixOfTasksAddedChangedAndDeleted:
    @pytest.fixture
    def push(self) -> Push:
        store = with_removed_task(with_retitled_task(_pulled(), 0, 0, "Alpha now"), 0, 2)
        return Push(_added(store, 1, "Golf", "local-golf"))

    def test_the_requests_come_in_the_order_of_the_status(self, push: Push) -> None:
        assert [(sent.method.value, sent.url.removeprefix(_LISTS)) for sent in push.sent] == [
            ("POST", "?previous=b"),
            ("PATCH", "/a"),
            ("DELETE", "/c"),
        ]

    def test_it_prints_the_lines_and_the_count(self, push: Push) -> None:
        assert push.lines == [
            "+ Golf (One)",
            "~ Alpha now (One)",
            "- Charlie (One)",
            "Sent 3 changes to Google.",
        ]


class TestAPushStoppedMidway:
    @pytest.fixture
    def push(self) -> Push:
        store = with_removed_task(_added(_pulled(), 1, "Golf", "local-golf"), 0, 0)
        return Push(store, failing_write=2)

    def test_it_says_how_many_were_sent_and_the_first_not_sent_with_its_mark(
        self, push: Push
    ) -> None:
        assert push.lines[-1] == (
            "Push stopped: 1 change sent, 1 not sent, the first of them - Alpha (One): "
            "HTTP 500: Backend Error. Run punch push again to send the rest."
        )

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_the_store_saved_keeps_the_task_made_as_sent(self, push: Push) -> None:
        assert [change for change in push.last_store.lists[0].tasks if change.id == "made-1"]


class TestAnAnswerToAnInsertThatIsNoTask:
    def test_it_stops_with_the_cause_and_the_mark_of_the_task_added(self) -> None:
        push = Push(_added(_pulled(), 1, "Golf", "local-golf"), answer={"kind": "tasks#task"})
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them + Golf (One): the answer "
            "of Google could not be read: the task has no id. Run punch push again to send the "
            "rest."
        )


class TestAnAnswerToAnInsertWithTheIdOfAnotherTask:
    @pytest.fixture
    def push(self) -> Push:
        answer = task_to_json(_TASKS[0])
        return Push(_added(_pulled(), 1, "Golf", "local-golf"), answer=answer)

    def test_it_stops_and_saves_nothing(self, push: Push) -> None:
        assert push.saved == []

    def test_it_stops_with_the_status_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_says_the_task_list_holds_that_task_already(self, push: Push) -> None:
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them + Golf (One): the answer "
            "of Google could not be read: the answer is of a task the task list holds already. "
            "Run punch push again to send the rest."
        )


class TestAStoreThatCannotBeSavedAfterAnInsert:
    def test_it_says_google_took_the_task_added_and_the_next_push_asks_for_a_pull(self) -> None:
        push = Push(_added(_pulled(), 1, "Golf", "local-golf"), save_error=OSError("disk full"))
        assert push.lines[-1] == (
            "Push stopped: 1 change sent, 0 not sent; Google took + Golf (One), but the store "
            "could not be written: disk full. The next push will ask for a pull first."
        )


class TestAStoreThatCannotBeSavedAfterADelete:
    def test_it_says_google_took_the_task_deleted(self) -> None:
        push = Push(with_removed_task(_pulled(), 0, 1), save_error=OSError("disk full"))
        assert push.lines[-1] == (
            "Push stopped: 1 change sent, 0 not sent; Google took - Bravo (One), but the store "
            "could not be written: disk full. The next push will ask for a pull first."
        )
