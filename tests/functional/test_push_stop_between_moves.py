"""The criterion of B-0029: a task moved to follow a task moved keeps its place when a push stops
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
from google_standin import Google, machine, serving, task_path

from punchlist.store import (
    Store,
    StoredList,
    load_store,
    pulled_store,
    with_added_task,
    with_moved_down_task,
    with_moved_up_task,
    with_outdented_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_TODAY = pytest.mark.xfail(strict=True, reason="B-0029: the task moved to follow is not placed")


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task, its position as wide as the ones Google gives."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_ONE_SUBTASK = (
    _task("a", "Alpha", "00000000000000000010"),
    _task("a1", "Alpha one", "00000000000000000010", "a"),
    _task("b", "Bravo", "00000000000000000020"),
    _task("c", "Charlie", "00000000000000000030"),
)
_TWO_SUBTASKS = (*_ONE_SUBTASK, _task("a2", "Alpha two", "00000000000000000020", "a"))
_FOUR = (
    _task("a", "Alpha", "00000000000000000010"),
    _task("b", "Bravo", "00000000000000000020"),
    _task("c", "Charlie", "00000000000000000030"),
    _task("d", "Delta", "00000000000000000040"),
)
_NO_CHANGE = "No change since the last pull.\n"
_ONE_DRAWN = ["Bravo", "Alpha", "Alpha one", "Charlie"]
_TWO_DRAWN = ["Bravo", "Alpha", "Alpha one", "Alpha two", "Charlie"]


def _pulled_store(tasks: tuple[Task, ...]) -> Store:
    """The task list as a pull leaves it: it holds the base of its tasks."""
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _made_top_level(store: Store, task_id: str) -> Store:
    """The store with that subtask made a top-level task again, made the way the view makes it."""
    return with_outdented_task(store, 0, _row(store, task_id))


def _item_store() -> Store:
    """Alpha moved below Bravo, then Alpha one made a top-level task below Alpha."""
    store = _pulled_store(_ONE_SUBTASK)
    store = with_moved_down_task(store, 0, _row(store, "a"))
    return _made_top_level(store, "a1")


def _added_below_the_follower_store() -> Store:
    """The item with Golf added below Alpha one."""
    store = _item_store()
    return with_added_task(
        store, 0, _row(store, "a1"), title="Golf", task_id="local-golf", below=True
    )


def _two_followers_store() -> Store:
    """Alpha moved below Bravo, then both its subtasks made top-level tasks below it."""
    store = _pulled_store(_TWO_SUBTASKS)
    store = with_moved_down_task(store, 0, _row(store, "a"))
    return _made_top_level(_made_top_level(store, "a2"), "a1")


def _moved_by_position_store() -> Store:
    """Bravo moved to the top and Delta moved up below it, so the view draws Bravo, Delta, Alpha,
    Charlie: the push moves Alpha, then Charlie after it, each under the parent it had."""
    store = _pulled_store(_FOUR)
    store = with_moved_up_task(store, 0, _row(store, "b"))
    store = with_moved_up_task(store, 0, _row(store, "d"))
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
    folder: Path,
    tasks: tuple[Task, ...],
    store: Store,
    failing_write: int,
    between: tuple[str, ...] = (),
) -> Iterator[_Run]:
    """A push that fails the write numbered `failing_write`, the commands of `between`, the order
    drawn, and the push run again against the stand-in made whole.

    A command of `between` that ends with another status than 0 raises, its output in the message.
    """
    for google in serving({"l1": "Errands"}, {"l1": tasks}, failing_write):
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


@dataclass
class _Through:
    """A push with no failure, with the stand-in."""

    google: Google
    push: subprocess.CompletedProcess[str]

    def writes(self) -> list[tuple[str, str, dict[str, list[str]], object]]:
        """Each write the push sent, as its method, path, query and body."""
        return [
            (method, path, self.google.query_of(index), body)
            for index, (method, path, body) in enumerate(self.google.requests)
            if method != "GET"
        ]


def _through(folder: Path, tasks: tuple[Task, ...], store: Store) -> Iterator[_Through]:
    """A push of the store with no write that fails."""
    for google in serving({"l1": "Errands"}, {"l1": tasks}):
        yield _Through(google, machine(google, folder, store)("push"))


def _move(task_id: str, **query: str) -> tuple[str, str, dict[str, list[str]], object]:
    """The write that moves that task, with that query."""
    path = f"{task_path('l1', task_id)}/move"
    return ("POST", path, {key: [value] for key, value in query.items()}, {})


@pytest.fixture(scope="class")
def item(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The item: the push stopped at its second write, the move of Alpha sent."""
    yield from _run(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, _item_store(), 2)


@pytest.fixture(scope="class")
def pulled_between(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The item, a pull that merges between the stop and the push run again."""
    yield from _run(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, _item_store(), 2, ("pull",))


@pytest.fixture(scope="class")
def added_below(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Golf added below Alpha one, the push stopped at its second write."""
    yield from _run(
        tmp_path_factory.mktemp("push"), _ONE_SUBTASK, _added_below_the_follower_store(), 2
    )


@pytest.fixture(scope="class")
def two_followers(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Two subtasks made top-level tasks below Alpha moved, stopped at the second write."""
    yield from _run(tmp_path_factory.mktemp("push"), _TWO_SUBTASKS, _two_followers_store(), 2)


@pytest.fixture(scope="class")
def one_follower_left(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The same store, the push stopped at its third write, so Alpha two alone is left."""
    yield from _run(tmp_path_factory.mktemp("push"), _TWO_SUBTASKS, _two_followers_store(), 3)


@pytest.fixture(scope="class")
def by_position(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """A follower under the parent it had, the push stopped at its second write."""
    yield from _run(tmp_path_factory.mktemp("push"), _FOUR, _moved_by_position_store(), 2)


@pytest.fixture(scope="class")
def through(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Through]:
    """The item pushed with no failure."""
    yield from _through(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, _item_store())


@pytest.fixture(scope="class")
def through_two(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Through]:
    """The store with two followers pushed with no failure."""
    yield from _through(tmp_path_factory.mktemp("push"), _TWO_SUBTASKS, _two_followers_store())


class TestAPushStoppedBetweenTheMoveOfATaskAndTheMoveOfTheTaskBelowIt:
    def test_it_says_in_one_line_that_one_change_was_sent_and_one_not(self, item: _Run) -> None:
        assert item.first.stdout == (
            "~ Alpha (Errands)\n"
            "~ Alpha one (Errands)\n"
            "~ Bravo (Errands)\n"
            "Push stopped: 1 change sent, 1 not sent, the first of them ~ Alpha one (Errands): "
            "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
        )

    def test_it_ends_with_the_status_one(self, item: _Run) -> None:
        assert item.first.returncode == 1

    def test_punch_status_no_longer_lists_the_task_moved_and_lists_the_rest(
        self, item: _Run
    ) -> None:
        assert item.status_between.stdout == "~ Alpha one (Errands)\n~ Bravo (Errands)\n"

    @_TODAY
    def test_the_view_still_draws_the_task_moved_below_the_task_moved(self, item: _Run) -> None:
        assert item.drawn_between == _ONE_DRAWN

    @_TODAY
    def test_the_push_run_again_names_the_task_moved_as_the_sibling_the_move_follows(
        self, item: _Run
    ) -> None:
        assert item.queries_of_the_second_push() == [{"previous": ["a"]}]

    def test_the_push_run_again_sends_the_one_change_left(self, item: _Run) -> None:
        assert item.again.stdout == (
            "~ Alpha one (Errands)\n~ Bravo (Errands)\nSent 1 change to Google.\n"
        )

    def test_the_push_run_again_ends_with_the_status_zero(self, item: _Run) -> None:
        assert item.again.returncode == 0

    @_TODAY
    def test_google_then_holds_the_tasks_where_the_view_drew_them(self, item: _Run) -> None:
        assert item.google.titles_under("l1", None) == _ONE_DRAWN

    def test_punch_status_then_says_there_is_no_change(self, item: _Run) -> None:
        assert item.status_after.stdout == _NO_CHANGE


class TestAPullThatMergesBetweenTheStopAndTheNextPush:
    @_TODAY
    def test_the_view_still_draws_the_task_moved_below_the_task_moved(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.drawn_between == _ONE_DRAWN

    @_TODAY
    def test_the_push_run_again_names_the_task_moved_as_the_sibling_the_move_follows(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.queries_of_the_second_push() == [{"previous": ["a"]}]

    @_TODAY
    def test_google_then_holds_the_tasks_where_the_view_drew_them(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.google.titles_under("l1", None) == _ONE_DRAWN


class TestAPushStoppedWithATaskAddedBelowTheTaskMovedToFollow:
    @_TODAY
    def test_the_view_still_draws_all_three_in_order(self, added_below: _Run) -> None:
        assert added_below.drawn_between == ["Bravo", "Alpha", "Alpha one", "Golf", "Charlie"]

    @_TODAY
    def test_the_push_run_again_makes_each_right_after_the_one_above_it(
        self, added_below: _Run
    ) -> None:
        assert added_below.queries_of_the_second_push() == [
            {"previous": ["a"]},
            {"previous": ["a1"]},
        ]

    @_TODAY
    def test_google_then_holds_the_tasks_where_the_view_drew_them(self, added_below: _Run) -> None:
        assert added_below.google.titles_under("l1", None) == [
            "Bravo",
            "Alpha",
            "Alpha one",
            "Golf",
            "Charlie",
        ]


class TestAPushStoppedAfterTheMoveOfATaskWithTwoTasksMovedInARowBelowIt:
    @_TODAY
    def test_the_view_still_draws_them_in_order(self, two_followers: _Run) -> None:
        assert two_followers.drawn_between == _TWO_DRAWN

    @_TODAY
    def test_the_push_run_again_moves_each_right_after_the_one_above_it(
        self, two_followers: _Run
    ) -> None:
        assert two_followers.queries_of_the_second_push() == [
            {"previous": ["a"]},
            {"previous": ["a1"]},
        ]

    @_TODAY
    def test_google_then_holds_them_in_order(self, two_followers: _Run) -> None:
        assert two_followers.google.titles_under("l1", None) == _TWO_DRAWN

    def test_punch_status_then_says_there_is_no_change(self, two_followers: _Run) -> None:
        assert two_followers.status_after.stdout == _NO_CHANGE


class TestAPushStoppedAfterTheFirstOfTwoTasksMovedBelowATaskMoved:
    @_TODAY
    def test_the_view_still_draws_the_second_below_the_first(self, one_follower_left: _Run) -> None:
        assert one_follower_left.drawn_between == _TWO_DRAWN

    @_TODAY
    def test_the_push_run_again_names_the_first_as_the_sibling_the_second_follows(
        self, one_follower_left: _Run
    ) -> None:
        assert one_follower_left.queries_of_the_second_push() == [{"previous": ["a1"]}]

    @_TODAY
    def test_google_then_holds_them_in_order(self, one_follower_left: _Run) -> None:
        assert one_follower_left.google.titles_under("l1", None) == _TWO_DRAWN


class TestAPushStoppedBeforeTheMoveOfATaskThatKeptItsParent:
    @_TODAY
    def test_the_view_still_draws_the_tasks_in_order(self, by_position: _Run) -> None:
        assert by_position.drawn_between == ["Bravo", "Delta", "Alpha", "Charlie"]

    @_TODAY
    def test_the_push_run_again_names_the_task_moved_as_the_sibling_the_move_follows(
        self, by_position: _Run
    ) -> None:
        assert by_position.queries_of_the_second_push() == [{"previous": ["a"]}]

    @_TODAY
    def test_google_then_holds_the_tasks_where_the_view_drew_them(self, by_position: _Run) -> None:
        assert by_position.google.titles_under("l1", None) == [
            "Bravo",
            "Delta",
            "Alpha",
            "Charlie",
        ]


class TestAPushThatRunsThrough:
    def test_it_moves_the_task_and_then_the_task_below_it(self, through: _Through) -> None:
        assert through.writes() == [_move("a", previous="b"), _move("a1", previous="a")]

    def test_it_ends_with_the_status_zero(self, through: _Through) -> None:
        assert through.push.returncode == 0

    def test_google_then_holds_the_tasks_where_the_view_drew_them(self, through: _Through) -> None:
        assert through.google.titles_under("l1", None) == _ONE_DRAWN

    def test_it_moves_two_tasks_below_each_one_after_the_other(self, through_two: _Through) -> None:
        assert through_two.writes() == [
            _move("a", previous="b"),
            _move("a1", previous="a"),
            _move("a2", previous="a1"),
        ]
