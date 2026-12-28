"""The run of the push over fakes for the tasks moved here: what it sends and in which order, with
which parent and previous sibling, what the store takes of the answers, what it prints, and the
moves it refuses before it sends anything.

Every effect is a fake over invented data, so no test reaches Google: the sending answers a POST to
the move of a task with the task at the parent and after the sibling, N counted from 1, a POST to
the tasks with a task of the id `made-N`, and a PATCH with the task changed by its body.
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
    with_added_list,
    with_added_task,
    with_indented_task,
    with_moved_down_task,
    with_moved_up_task,
    with_outdented_task,
    with_removed_task,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_API = "http://api.example/tasks/v1"
_NOW = 1000.0
_LIST = f"{_API}/lists/l1/tasks"
_MADE_AT_GOOGLE = "2026-12-28T12:00:00.000Z"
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


def _task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    status: TaskStatus = TaskStatus.NEEDS_ACTION,
    hidden: bool = False,
) -> Task:
    """An invented task."""
    return Task(id, title, "", status, None, None, "", parent, position, hidden, ())


_TASKS = (
    _task("a", "Alpha", "10"),
    _task("b", "Bravo", "20"),
    _task("c", "Charlie", "30"),
    _task("d", "Delta", "40"),
)


def _pulled(tasks: tuple[Task, ...] = _TASKS) -> Store:
    """The store as a pull leaves it: one task list holding the tasks and their base."""
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), tasks),)))


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the first task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _down(store: Store, task_id: str) -> Store:
    """The store with the task one place down, as the view moves it."""
    return with_moved_down_task(store, 0, _row(store, task_id))


@dataclass(frozen=True)
class Sent:
    """One request that writes, as the fake of the sending was given it."""

    method: WriteMethod
    url: str
    body: Mapping[str, object]


class Push:
    """One run of a push over fakes.

    The sending answers a move with the task of the address at the parent and after the previous
    sibling its query names, a POST to the tasks with a task of the id `made-N`, a
    PATCH with the task changed by the body; the request numbered `failing_write`, counted from 1,
    raises HttpError 500, and `answer` given is answered to a move as it is.
    """

    def __init__(
        self,
        store: Store,
        *,
        google: tuple[Task, ...] = _TASKS,
        failing_write: int | None = None,
        answer: dict[str, object] | None = None,
        dry_run: bool = False,
        save_error: Exception | None = None,
    ) -> None:
        token = token_to_text(Token("access-1", "refresh-1", _NOW + 60))
        self.files = {
            Path("token.json"): token,
            Path("client.json"): _CLIENT_TEXT,
            Path("store.json"): store_to_text(store),
        }
        self.google = {task.id: task for task in google}
        self.failing_write = failing_write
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
            read_text=lambda path: self.files[path],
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

    def _save(self, store: Store) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.saved.append(store)

    def _send_json(
        self, method: WriteMethod, url: str, bearer: str, body: Mapping[str, object]
    ) -> dict[str, object]:
        self.sent.append(Sent(method, url, body))
        if len(self.sent) == self.failing_write:
            raise HttpError(500, "Backend Error")
        address = urlparse(url)
        query = parse_qs(address.query)
        count = len(self.sent)
        if address.path.endswith("/move"):
            if self.answer is not None:
                return self.answer
            held = self.google[address.path.split("/")[-2]]
            previous = query.get("previous", [None])[0]
            moved = replace(
                held,
                parent=query.get("parent", [None])[0],
                position="0" if previous is None else self.google[previous].position + "5",
                updated=_MADE_AT_GOOGLE,
            )
            self.google[moved.id] = moved
            return task_to_json(moved)
        if method is WriteMethod.PATCH:
            held = self.google[address.path.rpartition("/")[2]]
            return {**task_to_json(held), **body}
        if method is WriteMethod.DELETE:
            return {}
        parent = query.get("parent", [None])[0]
        made = _task(f"made-{count}", str(body["title"]), f"P-{count}", parent)
        return task_to_json(replace(made, updated=_MADE_AT_GOOGLE))

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        if url.partition("?")[0] == f"{_API}/users/@me/lists":
            return {"items": [{"id": "l1", "title": "One"}]}
        return {"items": [task_to_json(task) for task in self.google.values()]}


class TestATaskMovedDown:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_down(_pulled(), "a"))

    def test_it_prints_the_two_lines_of_the_status_and_one_change_sent(self, push: Push) -> None:
        assert push.lines == ["~ Alpha (One)", "~ Bravo (One)", "Sent 1 change to Google."]

    def test_the_status_is_zero(self, push: Push) -> None:
        assert push.status == 0

    def test_it_posts_to_the_move_of_the_task_naming_the_sibling_it_follows_and_no_body(
        self, push: Push
    ) -> None:
        assert push.sent == [Sent(WriteMethod.POST, f"{_LIST}/a/move?previous=b", {})]

    def test_the_store_takes_the_position_google_gave_the_task(self, push: Push) -> None:
        assert {task.id: task.position for task in push.last_store.lists[0].tasks}["a"] == "205"

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0


class TestATaskMovedToTheFirstPlace:
    def test_the_move_names_no_parent_and_no_sibling(self) -> None:
        store = with_moved_up_task(_pulled(), 0, _row(_pulled(), "c"))
        store = with_moved_up_task(store, 0, _row(store, "c"))
        assert [sent.url for sent in Push(store).sent] == [f"{_LIST}/c/move"]


class TestATaskMadeASubtask:
    @pytest.fixture
    def push(self) -> Push:
        return Push(with_indented_task(_pulled(), 0, 1))

    def test_it_posts_to_the_move_naming_its_parent(self, push: Push) -> None:
        assert [sent.url for sent in push.sent] == [f"{_LIST}/b/move?parent=a"]

    def test_the_store_holds_the_task_under_its_parent(self, push: Push) -> None:
        assert {t.id: t.parent for t in push.last_store.lists[0].tasks}["b"] == "a"

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0


def _nested_and_out_again() -> Store:
    """Bravo made a subtask of Alpha and a top-level task again: it stands where it stood at
    Google, with a position of its own."""
    nested = with_indented_task(_pulled(), 0, 1)
    return with_outdented_task(nested, 0, _row(nested, "b"))


class TestATaskMadeASubtaskAndATopLevelTaskAgain:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_nested_and_out_again())

    def test_it_sends_nothing(self, push: Push) -> None:
        assert push.sent == []

    def test_it_says_it_sent_no_change_and_ends_with_zero(self, push: Push) -> None:
        assert (push.lines[-1], push.status) == ("Sent 0 changes to Google.", 0)

    def test_the_store_saved_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0

    def test_a_store_that_cannot_be_saved_gives_one_line_and_the_status_one(self) -> None:
        push = Push(_nested_and_out_again(), save_error=OSError("disk full"))
        assert (push.lines[-1], push.status) == (
            "Push stopped: nothing to send, but the store could not be written: disk full.",
            1,
        )


class TestATaskMovedAndRetitled:
    @pytest.fixture
    def push(self) -> Push:
        store = _down(_pulled(), "a")
        return Push(with_retitled_task(store, 0, _row(store, "a"), "Alpha now"))

    def test_it_sends_the_move_and_then_the_patch(self, push: Push) -> None:
        assert [(sent.method, sent.url) for sent in push.sent] == [
            (WriteMethod.POST, f"{_LIST}/a/move?previous=b"),
            (WriteMethod.PATCH, f"{_LIST}/a"),
        ]

    def test_it_sends_the_patch_with_the_title_alone(self, push: Push) -> None:
        assert push.sent[1].body == {"title": "Alpha now"}

    def test_it_counts_the_two_requests(self, push: Push) -> None:
        assert push.lines[-1] == "Sent 2 changes to Google."

    def test_the_store_holds_the_title_and_the_position_and_no_change(self, push: Push) -> None:
        held = {task.id: task for task in push.last_store.lists[0].tasks}["a"]
        assert (held.title, held.position, local_change_count(push.last_store)) == (
            "Alpha now",
            "205",
            0,
        )

    def test_the_store_saved_after_the_move_holds_the_title_still_to_send(self, push: Push) -> None:
        held = {task.id: task for task in push.saved[0].lists[0].tasks}["a"]
        assert (held.title, held.position) == ("Alpha now", "205")


class TestAMoveBesideATaskAddedAndATaskDeleted:
    @pytest.fixture
    def push(self) -> Push:
        store = _down(_pulled(), "a")
        store = with_added_task(
            store, 0, _row(store, "a"), title="Golf", task_id="local-golf", below=True
        )
        return Push(with_removed_task(store, 0, _row(store, "d")))

    def test_it_sends_the_move_the_insert_then_the_delete(self, push: Push) -> None:
        assert [(sent.method, sent.url) for sent in push.sent] == [
            (WriteMethod.POST, f"{_LIST}/a/move?previous=b"),
            (WriteMethod.POST, f"{_LIST}?previous=a"),
            (WriteMethod.DELETE, f"{_LIST}/d"),
        ]

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0


class TestATaskMadeASubtaskOfATaskAddedHere:
    @pytest.fixture
    def push(self) -> Push:
        store = with_added_task(
            _pulled(), 0, _row(_pulled(), "a"), title="Golf", task_id="local-golf", below=True
        )
        return Push(with_indented_task(store, 0, _row(store, "b")))

    def test_the_move_names_the_id_google_made_for_the_parent(self, push: Push) -> None:
        assert [sent.url for sent in push.sent] == [
            f"{_LIST}?previous=a",
            f"{_LIST}/b/move?parent=made-1",
        ]

    def test_the_store_holds_no_change(self, push: Push) -> None:
        assert local_change_count(push.last_store) == 0


class TestAPushStoppedAtAMove:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_down(_pulled(), "a"), failing_write=1)

    def test_it_names_the_task_moved_with_the_mark_of_the_status(self, push: Push) -> None:
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them ~ Alpha (One): "
            "HTTP 500: Backend Error. Run punch push again to send the rest."
        )

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_saves_nothing(self, push: Push) -> None:
        assert push.saved == []


class TestAPushStoppedBetweenTwoMoves:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_down(_down(_pulled(), "a"), "c"), failing_write=2)

    def test_it_says_one_change_was_sent_and_names_the_second_move(self, push: Push) -> None:
        assert push.lines[-1] == (
            "Push stopped: 1 change sent, 1 not sent, the first of them ~ Charlie (One): "
            "HTTP 500: Backend Error. Run punch push again to send the rest."
        )

    def test_the_store_saved_keeps_the_second_pair_and_the_sibling_not_yet_settled_as_changes(
        self, push: Push
    ) -> None:
        assert local_change_count(push.last_store) == 3


class TestAnAnswerOfAnotherTask:
    def test_the_push_stops_and_says_the_answer_is_of_another_task(self) -> None:
        push = Push(_down(_pulled(), "a"), answer=task_to_json(_TASKS[1]))
        assert push.lines[-1] == (
            "Push stopped: 0 changes sent, 1 not sent, the first of them ~ Alpha (One): the "
            "answer of Google could not be read: the answer is of another task. Run punch push "
            "again to send the rest."
        )


_HIDDEN = (
    _task("a", "Alpha", "10"),
    _task("b", "Bravo", "20", status=TaskStatus.COMPLETED, hidden=True),
    _task("c", "Charlie", "30", status=TaskStatus.COMPLETED),
)


class TestATaskBothCompletedAndHiddenThatWasMoved:
    @pytest.fixture
    def push(self) -> Push:
        return Push(_down(_pulled(_HIDDEN), "b"), google=_HIDDEN)

    def test_it_prints_the_lines_and_the_refusal_naming_the_task(self, push: Push) -> None:
        assert push.lines == [
            "~ Bravo (One)",
            "~ Charlie (One)",
            "Nothing pushed: a task both completed and hidden by Google cannot be moved or made "
            "a subtask: Bravo (One).",
        ]

    def test_the_status_is_one(self, push: Push) -> None:
        assert push.status == 1

    def test_it_sends_nothing(self, push: Push) -> None:
        assert push.sent == []

    def test_it_saves_nothing(self, push: Push) -> None:
        assert push.saved == []


class TestADryRunOverATaskBothCompletedAndHiddenThatWasMoved:
    def test_it_prints_the_lines_alone_and_ends_with_zero(self) -> None:
        push = Push(_down(_pulled(_HIDDEN), "b"), google=_HIDDEN, dry_run=True)
        assert (push.lines, push.status) == (["~ Bravo (One)", "~ Charlie (One)"], 0)


class TestAMoveWhileAKindIsNotBuiltYet:
    @pytest.fixture
    def push(self) -> Push:
        added = with_added_list(_down(_pulled(), "a"), 0, title="Fresh", list_id="x", below=True)
        return Push(added)

    def test_the_line_names_the_task_list_added_alone(self, push: Push) -> None:
        assert push.lines[-1] == "Nothing pushed: sending a task list added is not built yet."

    def test_it_sends_nothing(self, push: Push) -> None:
        assert push.sent == []
