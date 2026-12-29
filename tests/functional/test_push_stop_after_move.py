"""The criterion of B-0024: a task added below a task moved keeps its place when a push stops
between them and is run again.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store made by the functions of the store module that the view calls, a token and a client
file; the address of the tasks and the address of the renewal point at the stand-in on the loopback
of `google_standin`, which fails the write the scenario names with the status 500, moves a task and
makes a task right after the sibling its query names, and records every request. The order the view
draws is the order of `arranged_tasks` over the store file the command left. Each scenario runs the
command once per class. No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, machine, serving

from punchlist.store import (
    Store,
    StoredList,
    load_store,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_moved_down_task,
    with_moved_up_task,
    with_removed_task,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_NOT_FIXED_YET = pytest.mark.xfail(
    strict=True, reason="B-0024: a task added below a task moved is placed before it"
)


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task, its position as wide as the ones Google gives."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_ERRANDS = (
    _task("a", "Alpha", "00000000000000000010"),
    _task("b", "Bravo", "00000000000000000020"),
    _task("c", "Charlie", "00000000000000000030"),
    _task("d", "Delta", "00000000000000000040"),
    _task("d1", "Delta one", "00000000000000000010", "d"),
    _task("d2", "Delta two", "00000000000000000020", "d"),
)
_LISTS = {"l1": "Errands"}
_NO_CHANGE = "No change since the last pull.\n"
_TWO_DRAWN = ["Bravo", "Alpha", "Golf", "Hotel", "Charlie", "Delta", "Delta one", "Delta two"]
_TWO_AT_GOOGLE = ["Bravo", "Alpha", "Golf", "Hotel", "Charlie", "Delta"]


def _pulled_store() -> Store:
    """The task list as a pull leaves it: it holds the base of its tasks."""
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), _ERRANDS),)))


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _moved_below_bravo() -> Store:
    """The pulled store with Alpha moved down below Bravo, made the way the view makes it."""
    store = _pulled_store()
    return with_moved_down_task(store, 0, _row(store, "a"))


def _added_below(store: Store, above: str, title: str) -> Store:
    """The store with a task of that title added below the task `above`, made as the view does."""
    return with_added_task(
        store, 0, _row(store, above), title=title, task_id=f"local-{title.lower()}", below=True
    )


def _item_store() -> Store:
    """Alpha moved below Bravo, Golf added below Alpha, Charlie retitled and Delta deleted."""
    store = _added_below(_moved_below_bravo(), "a", "Golf")
    store = with_retitled_task(store, 0, _row(store, "c"), "Charlie now")
    return with_removed_task(store, 0, _row(store, "d"))


def _two_added_store() -> Store:
    """Alpha moved below Bravo, Golf added below Alpha and Hotel added below Golf."""
    return _added_below(_added_below(_moved_below_bravo(), "a", "Golf"), "local-golf", "Hotel")


def _subtask_store() -> Store:
    """Alpha moved below Bravo, Golf added below Alpha and made a subtask of Alpha."""
    store = _added_below(_moved_below_bravo(), "a", "Golf")
    return with_indented_task(store, 0, _row(store, "local-golf"))


def _moved_after_added_store() -> Store:
    """Alpha moved below Bravo, Golf added below Alpha and Delta moved up above Charlie."""
    store = _added_below(_moved_below_bravo(), "a", "Golf")
    return with_moved_up_task(store, 0, _row(store, "d"))


def _drawn(folder: Path) -> list[str]:
    """The titles of the tasks in the order the view draws them from the store file."""
    store = load_store(
        folder / "state" / "store.json", read_text=lambda path: path.read_text(encoding="utf-8")
    )
    return [task.title for task, _ in arranged_tasks(store.lists[0].tasks)]


@dataclass
class _Run:
    """A push that stopped, what was read after it, and the push run again, with the stand-in."""

    google: Google
    first: subprocess.CompletedProcess[str]
    status_between: subprocess.CompletedProcess[str]
    drawn_between: list[str]
    requests_before_again: int
    again: subprocess.CompletedProcess[str]
    status_after: subprocess.CompletedProcess[str]

    def queries_of_the_second_push(self) -> list[dict[str, list[str]]]:
        """The query of each write the push run again sent, in order."""
        return [
            self.google.query_of(index)
            for index, (method, _, _) in enumerate(self.google.requests)
            if index >= self.requests_before_again and method != "GET"
        ]


def _run(
    folder: Path, store: Store, failing_write: int, between: tuple[str, ...] = ()
) -> Iterator[_Run]:
    """A push that fails the write numbered `failing_write`, the commands of `between`, the order
    drawn, and the push run again against the stand-in made whole.

    A command of `between` that ends with another status than 0 raises, its output in the message.
    """
    for google in serving(_LISTS, {"l1": _ERRANDS}, failing_write):
        punch = machine(google, folder, store)
        first = punch("push")
        status = punch("status")
        for command in between:
            done = punch(command)
            if done.returncode != 0:
                raise RuntimeError(
                    f"punch {command} ended with {done.returncode}: {done.stdout}{done.stderr}"
                )
        drawn = _drawn(folder)
        google.failing_write = None
        count = len(google.requests)
        again = punch("push")
        yield _Run(google, first, status, drawn, count, again, punch("status"))


@pytest.fixture(scope="class")
def item(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The item: the push stopped at its second write, the move of Alpha sent."""
    yield from _run(tmp_path_factory.mktemp("push"), _item_store(), 2)


@pytest.fixture(scope="class")
def stopped_after_the_move(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Golf and Hotel added below Alpha moved, the push stopped at its second write."""
    yield from _run(tmp_path_factory.mktemp("push"), _two_added_store(), 2)


@pytest.fixture(scope="class")
def stopped_after_the_first_insert(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The same store, the push stopped at its third write, so Hotel alone is left."""
    yield from _run(tmp_path_factory.mktemp("push"), _two_added_store(), 3)


@pytest.fixture(scope="class")
def pulled_between(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The item, a pull that merges between the stop and the push run again."""
    yield from _run(tmp_path_factory.mktemp("push"), _item_store(), 2, ("pull",))


@pytest.fixture(scope="class")
def subtask(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Golf made a subtask of Alpha moved, the push stopped at its second write."""
    yield from _run(tmp_path_factory.mktemp("push"), _subtask_store(), 2)


@pytest.fixture(scope="class")
def moved_after_added(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Golf added below Alpha moved and Delta moved up, the push stopped at its second write."""
    yield from _run(tmp_path_factory.mktemp("push"), _moved_after_added_store(), 2)


class TestAPushStoppedAfterTheMoveOfATaskWithATaskAddedBelowIt:
    def test_it_says_in_one_line_that_one_change_was_sent_and_five_not(self, item: _Run) -> None:
        assert item.first.stdout == (
            "+ Golf (Errands)\n"
            "~ Alpha (Errands)\n"
            "~ Bravo (Errands)\n"
            "~ Charlie now (Errands)\n"
            "- Delta (Errands)\n"
            "- Delta one (Errands)\n"
            "- Delta two (Errands)\n"
            "Push stopped: 1 change sent, 5 not sent, the first of them + Golf (Errands): "
            "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
        )

    def test_it_ends_with_the_status_one(self, item: _Run) -> None:
        assert item.first.returncode == 1

    def test_punch_status_no_longer_lists_the_task_moved_and_lists_the_rest(
        self, item: _Run
    ) -> None:
        assert item.status_between.stdout == (
            "+ Golf (Errands)\n"
            "~ Bravo (Errands)\n"
            "~ Charlie now (Errands)\n"
            "- Delta (Errands)\n"
            "- Delta one (Errands)\n"
            "- Delta two (Errands)\n"
        )

    @_NOT_FIXED_YET
    def test_the_view_still_draws_the_task_added_below_the_task_moved(self, item: _Run) -> None:
        assert item.drawn_between == ["Bravo", "Alpha", "Golf", "Charlie now"]

    @_NOT_FIXED_YET
    def test_the_push_run_again_names_the_task_moved_as_the_sibling_the_insert_follows(
        self, item: _Run
    ) -> None:
        assert item.queries_of_the_second_push()[0] == {"previous": ["a"]}

    def test_the_push_run_again_sends_the_five_changes_left(self, item: _Run) -> None:
        assert item.again.stdout == (
            "+ Golf (Errands)\n"
            "~ Bravo (Errands)\n"
            "~ Charlie now (Errands)\n"
            "- Delta (Errands)\n"
            "- Delta one (Errands)\n"
            "- Delta two (Errands)\n"
            "Sent 5 changes to Google.\n"
        )

    def test_the_push_run_again_ends_with_the_status_zero(self, item: _Run) -> None:
        assert item.again.returncode == 0

    @_NOT_FIXED_YET
    def test_google_then_holds_the_task_added_right_below_the_task_moved(self, item: _Run) -> None:
        assert item.google.titles_under("l1", None) == ["Bravo", "Alpha", "Golf", "Charlie now"]

    def test_punch_status_then_says_there_is_no_change(self, item: _Run) -> None:
        assert item.status_after.stdout == _NO_CHANGE


class TestAPushStoppedAfterTheMoveOfATaskWithTwoTasksAddedInARowBelowIt:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_them_in_the_order_they_were_added(
        self, stopped_after_the_move: _Run
    ) -> None:
        assert stopped_after_the_move.drawn_between == _TWO_DRAWN

    @_NOT_FIXED_YET
    def test_the_push_run_again_makes_each_right_after_the_one_before_it(
        self, stopped_after_the_move: _Run
    ) -> None:
        assert stopped_after_the_move.queries_of_the_second_push() == [
            {"previous": ["a"]},
            {"previous": ["made-1"]},
        ]

    @_NOT_FIXED_YET
    def test_google_then_holds_them_in_the_order_they_were_added(
        self, stopped_after_the_move: _Run
    ) -> None:
        assert stopped_after_the_move.google.titles_under("l1", None) == _TWO_AT_GOOGLE

    def test_punch_status_then_says_there_is_no_change(self, stopped_after_the_move: _Run) -> None:
        assert stopped_after_the_move.status_after.stdout == _NO_CHANGE


class TestAPushStoppedAfterTheFirstOfTwoTasksAddedBelowATaskMoved:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_the_second_below_the_first(
        self, stopped_after_the_first_insert: _Run
    ) -> None:
        assert stopped_after_the_first_insert.drawn_between == _TWO_DRAWN

    @_NOT_FIXED_YET
    def test_the_push_run_again_names_the_id_google_gave_the_first(
        self, stopped_after_the_first_insert: _Run
    ) -> None:
        assert stopped_after_the_first_insert.queries_of_the_second_push() == [
            {"previous": ["made-1"]}
        ]

    @_NOT_FIXED_YET
    def test_google_then_holds_the_second_right_below_the_first(
        self, stopped_after_the_first_insert: _Run
    ) -> None:
        assert stopped_after_the_first_insert.google.titles_under("l1", None) == _TWO_AT_GOOGLE


class TestAPullThatMergesBetweenTheStopAndTheNextPush:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_the_task_added_below_the_task_moved(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.drawn_between == ["Bravo", "Alpha", "Golf", "Charlie now"]

    @_NOT_FIXED_YET
    def test_the_push_run_again_names_the_task_moved_as_the_sibling_the_insert_follows(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.queries_of_the_second_push()[0] == {"previous": ["a"]}

    @_NOT_FIXED_YET
    def test_google_then_holds_the_task_added_right_below_the_task_moved(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.google.titles_under("l1", None) == [
            "Bravo",
            "Alpha",
            "Golf",
            "Charlie now",
        ]


class TestAPushStoppedAfterTheMoveOfATaskWithASubtaskAddedUnderIt:
    def test_the_view_still_draws_the_subtask_under_the_task_moved(self, subtask: _Run) -> None:
        assert subtask.drawn_between == [
            "Bravo",
            "Alpha",
            "Golf",
            "Charlie",
            "Delta",
            "Delta one",
            "Delta two",
        ]

    def test_the_push_run_again_makes_it_under_the_task_moved_with_no_sibling(
        self, subtask: _Run
    ) -> None:
        assert subtask.queries_of_the_second_push() == [{"parent": ["a"]}]

    def test_google_then_holds_the_subtask_under_the_task_moved(self, subtask: _Run) -> None:
        assert subtask.google.titles_under("l1", "a") == ["Golf"]

    def test_google_then_holds_the_top_level_tasks_where_the_view_drew_them(
        self, subtask: _Run
    ) -> None:
        assert subtask.google.titles_under("l1", None) == ["Bravo", "Alpha", "Charlie", "Delta"]


class TestAPushStoppedAfterTheMoveOfATaskWithATaskAddedAndATaskMovedBelowIt:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_the_task_added_below_the_task_moved(
        self, moved_after_added: _Run
    ) -> None:
        assert moved_after_added.drawn_between == [
            "Bravo",
            "Alpha",
            "Golf",
            "Delta",
            "Delta one",
            "Delta two",
            "Charlie",
        ]

    @_NOT_FIXED_YET
    def test_the_push_run_again_sends_the_insert_after_the_task_moved_then_the_other_move(
        self, moved_after_added: _Run
    ) -> None:
        assert moved_after_added.queries_of_the_second_push() == [
            {"previous": ["a"]},
            {"previous": ["d"]},
        ]

    @_NOT_FIXED_YET
    def test_google_then_holds_the_tasks_where_the_view_drew_them(
        self, moved_after_added: _Run
    ) -> None:
        assert moved_after_added.google.titles_under("l1", None) == [
            "Bravo",
            "Alpha",
            "Golf",
            "Delta",
            "Charlie",
        ]
