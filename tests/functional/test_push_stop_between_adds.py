"""The criterion of B-0021: two tasks added one after the other keep their order when a push stops
between them and is run again.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store made by the functions of the store module that the view calls, a token and a client
file; the address of the tasks and the address of the renewal point at the stand-in on the loopback
of `google_standin`, which fails the write the scenario names with the status 500, makes a task
right after the sibling its query names and records every request. The order the view draws is the
order of `arranged_tasks` over the store file the command left. Each scenario runs the command once
per class. No test reaches Google or opens a browser.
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
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

# The one mark of the tests that fail until B-0021 is fixed; the last Task of B-0021 removes it.
_NOT_FIXED_YET = pytest.mark.xfail(
    strict=True, reason="B-0021: a task added after a task already sent is placed before it"
)


def _task(id: str, title: str, position: str) -> Task:
    """An invented task, its position as wide as the ones Google gives."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ERRANDS = (
    _task("a", "Alpha", "00000000000000000010"),
    _task("b", "Bravo", "00000000000000000020"),
)
_LISTS = {"l1": "Errands"}
_NO_CHANGE = "No change since the last pull.\n"


def _pulled_store() -> Store:
    """The task list as a pull leaves it: it holds the base of its tasks."""
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), _ERRANDS),)))


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _added_in_a_row(titles: tuple[str, ...]) -> Store:
    """The pulled store with each title added below the one before it, the first below Alpha,
    each made the way the view makes it."""
    store, above = _pulled_store(), "a"
    for title in titles:
        task_id = f"local-{title.lower()}"
        store = with_added_task(
            store, 0, _row(store, above), title=title, task_id=task_id, below=True
        )
        above = task_id
    return store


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
def two_added(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Golf below Alpha and Hotel below Golf, the push stopped at its second write."""
    yield from _run(tmp_path_factory.mktemp("push"), _added_in_a_row(("Golf", "Hotel")), 2)


class TestAPushStoppedBetweenTwoTasksAddedOneBelowTheOther:
    def test_it_says_in_one_line_that_one_change_was_sent_and_one_not(
        self, two_added: _Run
    ) -> None:
        assert two_added.first.stdout == (
            "+ Golf (Errands)\n"
            "+ Hotel (Errands)\n"
            "Push stopped: 1 change sent, 1 not sent, the first of them + Hotel (Errands): "
            "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
        )

    def test_it_ends_with_the_status_one(self, two_added: _Run) -> None:
        assert two_added.first.returncode == 1

    def test_punch_status_lists_the_second_task_alone(self, two_added: _Run) -> None:
        assert two_added.status_between.stdout == "+ Hotel (Errands)\n"

    @_NOT_FIXED_YET
    def test_the_view_still_draws_the_second_task_below_the_first(self, two_added: _Run) -> None:
        assert two_added.drawn_between == ["Alpha", "Golf", "Hotel", "Bravo"]

    @_NOT_FIXED_YET
    def test_the_push_run_again_names_the_id_google_gave_the_first_as_the_sibling_it_follows(
        self, two_added: _Run
    ) -> None:
        assert two_added.queries_of_the_second_push() == [{"previous": ["made-1"]}]

    def test_the_push_run_again_sends_the_second_task_and_ends_with_zero(
        self, two_added: _Run
    ) -> None:
        assert (two_added.again.stdout, two_added.again.returncode) == (
            "+ Hotel (Errands)\nSent 1 change to Google.\n",
            0,
        )

    @_NOT_FIXED_YET
    def test_google_then_holds_the_second_task_right_below_the_first(self, two_added: _Run) -> None:
        assert two_added.google.titles_under("l1", None) == ["Alpha", "Golf", "Hotel", "Bravo"]

    def test_punch_status_then_says_there_is_no_change(self, two_added: _Run) -> None:
        assert two_added.status_after.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def three_added(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Golf below Alpha, Hotel below Golf and India below Hotel, the push stopped at its second
    write, so Hotel and India are left."""
    yield from _run(tmp_path_factory.mktemp("push"), _added_in_a_row(("Golf", "Hotel", "India")), 2)


class TestAPushStoppedAfterTheFirstOfThreeTasksAddedInARow:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_them_in_the_order_they_were_added(
        self, three_added: _Run
    ) -> None:
        assert three_added.drawn_between == ["Alpha", "Golf", "Hotel", "India", "Bravo"]

    @_NOT_FIXED_YET
    def test_the_push_run_again_makes_each_right_after_the_one_made_before_it(
        self, three_added: _Run
    ) -> None:
        assert three_added.queries_of_the_second_push() == [
            {"previous": ["made-1"]},
            {"previous": ["made-2"]},
        ]

    @_NOT_FIXED_YET
    def test_google_then_holds_them_in_the_order_they_were_added(self, three_added: _Run) -> None:
        assert three_added.google.titles_under("l1", None) == [
            "Alpha",
            "Golf",
            "Hotel",
            "India",
            "Bravo",
        ]

    def test_punch_status_then_says_there_is_no_change(self, three_added: _Run) -> None:
        assert three_added.status_after.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def stopped_at_the_last_of_three(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The same three tasks, the push stopped at its third write, so India alone is left."""
    yield from _run(tmp_path_factory.mktemp("push"), _added_in_a_row(("Golf", "Hotel", "India")), 3)


class TestAPushStoppedBeforeTheLastOfThreeTasksAddedInARow:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_them_in_the_order_they_were_added(
        self, stopped_at_the_last_of_three: _Run
    ) -> None:
        assert stopped_at_the_last_of_three.drawn_between == [
            "Alpha",
            "Golf",
            "Hotel",
            "India",
            "Bravo",
        ]

    @_NOT_FIXED_YET
    def test_the_push_run_again_makes_the_last_right_after_the_second(
        self, stopped_at_the_last_of_three: _Run
    ) -> None:
        assert stopped_at_the_last_of_three.queries_of_the_second_push() == [
            {"previous": ["made-2"]}
        ]


def _with_a_subtask_and_a_sibling() -> Store:
    """Golf below Alpha, Hotel below Golf made a subtask of Golf and India below Golf, so it
    stands after Golf and its subtask."""
    store = _added_in_a_row(("Golf", "Hotel"))
    store = with_indented_task(store, 0, _row(store, "local-hotel"))
    return with_added_task(
        store, 0, _row(store, "local-golf"), title="India", task_id="local-india", below=True
    )


@pytest.fixture(scope="class")
def subtask_and_sibling(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Golf below Alpha, Hotel its subtask and India below Golf, the push stopped at its second
    write, so India, sent before the subtask, is the one left first."""
    yield from _run(tmp_path_factory.mktemp("push"), _with_a_subtask_and_a_sibling(), 2)


class TestAPushStoppedAfterATaskWhoseSubtaskAndSiblingAreLeft:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_the_sibling_below_the_task_and_its_subtask(
        self, subtask_and_sibling: _Run
    ) -> None:
        assert subtask_and_sibling.drawn_between == ["Alpha", "Golf", "Hotel", "India", "Bravo"]

    @_NOT_FIXED_YET
    def test_the_push_run_again_makes_the_sibling_after_the_task_and_the_subtask_under_it(
        self, subtask_and_sibling: _Run
    ) -> None:
        assert subtask_and_sibling.queries_of_the_second_push() == [
            {"previous": ["made-1"]},
            {"parent": ["made-1"]},
        ]

    def test_google_then_holds_the_subtask_under_the_task_made_first(
        self, subtask_and_sibling: _Run
    ) -> None:
        assert subtask_and_sibling.google.titles_under("l1", "made-1") == ["Hotel"]

    @_NOT_FIXED_YET
    def test_google_then_holds_the_sibling_right_below_the_task(
        self, subtask_and_sibling: _Run
    ) -> None:
        assert subtask_and_sibling.google.titles_under("l1", None) == [
            "Alpha",
            "Golf",
            "India",
            "Bravo",
        ]

    def test_punch_status_then_says_there_is_no_change(self, subtask_and_sibling: _Run) -> None:
        assert subtask_and_sibling.status_after.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def pulled_between(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """The push of two tasks added stopped at its second write, a pull that merges, the push run
    again."""
    yield from _run(
        tmp_path_factory.mktemp("push"), _added_in_a_row(("Golf", "Hotel")), 2, ("pull",)
    )


class TestAPullThatMergesBetweenTheStopAndTheNextPush:
    @_NOT_FIXED_YET
    def test_the_view_still_draws_the_second_task_below_the_first(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.drawn_between == ["Alpha", "Golf", "Hotel", "Bravo"]

    @_NOT_FIXED_YET
    def test_the_push_run_again_names_the_id_google_gave_the_first(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.queries_of_the_second_push() == [{"previous": ["made-1"]}]

    @_NOT_FIXED_YET
    def test_google_then_holds_the_second_task_right_below_the_first(
        self, pulled_between: _Run
    ) -> None:
        assert pulled_between.google.titles_under("l1", None) == [
            "Alpha",
            "Golf",
            "Hotel",
            "Bravo",
        ]
