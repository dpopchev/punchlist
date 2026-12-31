"""The expected of B-0034: a task made a subtask on one side that holds a subtask on the other is a
conflict of punch pull, so no store holds two levels of subtasks and no push is refused for them.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the addresses of the tasks and of the renewal point at
the stand-in on the loopback of `google_standin`. A change here is made with the functions of the
store and a change at Google in what the stand-in holds before the command runs. No test reaches
Google or opens a browser.
"""

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, Punch, machine, serving
from piped_view import run_view

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    with_added_task,
    with_indented_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks, task_to_json
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(task_id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


_LISTS = {"l1": "Errands"}
_TASKS = {
    "l1": (
        _task("a", "Alpha", "00000010"),
        _task("b", "Bravo", "00000020"),
        _task("c", "Charlie", "00000030"),
    )
}

# The titles of a task list under each parent: the top level, under Alpha and under Bravo.
_Outline = tuple[list[str], list[str], list[str]]


def _pulled_store() -> Store:
    """The store as the last pull left it, with no change made here."""
    read = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS["l1"]),))
    return pulled_store(Store(), read)


def _row(store: Store, title: str) -> int:
    """The row of the task of that title."""
    return [task.title for task, _ in arranged_tasks(store.lists[0].tasks)].index(title)


def _bravo_nested() -> Store:
    """Bravo made a subtask of Alpha here."""
    store = _pulled_store()
    return with_indented_task(store, 0, _row(store, "Bravo"))


def _bravo_given_a_new_subtask() -> Store:
    """Bravo Sub added here and made a subtask of Bravo."""
    store = with_added_task(_pulled_store(), 0, 1, title="Bravo Sub", task_id="local-1", below=True)
    return with_indented_task(store, 0, _row(store, "Bravo Sub"))


def _charlie_moved_under_bravo() -> Store:
    """Charlie made a subtask of Bravo here."""
    store = _pulled_store()
    return with_indented_task(store, 0, _row(store, "Charlie"))


def _nest(google: Google, task_id: str, parent: str) -> None:
    """The task made a subtask at Google."""
    next(task for task in google.tasks["l1"] if task["id"] == task_id)["parent"] = parent


def _subtask_added_at_google(google: Google) -> None:
    google.tasks["l1"].append(task_to_json(_task("x", "Bravo Sub", "00000001", "b")))


def _bravo_nested_at_google(google: Google) -> None:
    _nest(google, "b", "a")


def _charlie_moved_at_google(google: Google) -> None:
    _nest(google, "c", "b")


def _alpha_nested_at_google(google: Google) -> None:
    _nest(google, "a", "c")


def _alpha_under_bravo_at_google(google: Google) -> None:
    _nest(google, "a", "b")


@dataclass(frozen=True)
class _Case:
    """What is changed on each side, and the outline each side of a choice leaves."""

    here: Callable[[], Store]
    at_google: Callable[[Google], None]
    mine: _Outline
    theirs: _Outline


_CASES = {
    "added at google": _Case(
        _bravo_nested,
        _subtask_added_at_google,
        (["Alpha", "Bravo Sub", "Charlie"], ["Bravo"], []),
        (["Alpha", "Bravo", "Charlie"], [], ["Bravo Sub"]),
    ),
    "added here": _Case(
        _bravo_given_a_new_subtask,
        _bravo_nested_at_google,
        (["Alpha", "Bravo", "Charlie"], [], ["Bravo Sub"]),
        (["Alpha", "Bravo Sub", "Charlie"], ["Bravo"], []),
    ),
    "moved at google": _Case(
        _bravo_nested,
        _charlie_moved_at_google,
        (["Alpha", "Charlie"], ["Bravo"], []),
        (["Alpha", "Bravo"], [], ["Charlie"]),
    ),
    "moved here": _Case(
        _charlie_moved_under_bravo,
        _bravo_nested_at_google,
        (["Alpha", "Bravo"], [], ["Charlie"]),
        (["Alpha", "Charlie"], ["Bravo"], []),
    ),
}


@dataclass
class _Ran:
    """A machine of one case, what the first command there did and the store file around it."""

    google: Google
    folder: Path
    punch: Punch
    done: subprocess.CompletedProcess[str]
    before: bytes

    def store_bytes(self) -> bytes:
        return (self.folder / "state" / "store.json").read_bytes()

    def outline(self) -> _Outline:
        """The titles the store file holds, at the top level, under Alpha and under Bravo."""
        tasks = store_from_text(self.store_bytes().decode("utf-8")).lists[0].tasks
        top, alpha, bravo = (
            [
                task.title
                for task in sorted(tasks, key=lambda task: task.position)
                if task.parent == parent
            ]
            for parent in (None, "a", "b")
        )
        return top, alpha, bravo

    def google_outline(self) -> _Outline:
        top, alpha, bravo = (self.google.titles_under("l1", each) for each in (None, "a", "b"))
        return top, alpha, bravo


def _ran(factory: pytest.TempPathFactory, case: _Case, *arguments: str) -> Iterator[_Ran]:
    """The machine of the case after `punch` ran there with the arguments."""
    for google in serving(_LISTS, dict(_TASKS)):
        case.at_google(google)
        folder = factory.mktemp("nested")
        punch = machine(google, folder, case.here())
        before = (folder / "state" / "store.json").read_bytes()
        yield _Ran(google, folder, punch, punch(*arguments), before)


@pytest.fixture(scope="class", params=list(_CASES))
def name(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture(scope="class", params=["--mine", "--theirs"])
def option(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture(scope="class", params=["m", "t"])
def key(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture(scope="class")
def shown(tmp_path_factory: pytest.TempPathFactory, name: str) -> Iterator[_Ran]:
    """The case after a pull with no side."""
    yield from _ran(tmp_path_factory, _CASES[name], "pull")


@pytest.fixture(scope="class")
def sided(tmp_path_factory: pytest.TempPathFactory, name: str, option: str) -> Iterator[_Ran]:
    """The case after a pull with one side."""
    yield from _ran(tmp_path_factory, _CASES[name], "pull", option)


@pytest.fixture(scope="class")
def pushed(sided: _Ran) -> subprocess.CompletedProcess[str]:
    return sided.punch("push")


@pytest.mark.xfail(strict=True, reason="B-0034")
class TestWithNoSide:
    def test_it_ends_with_the_status_of_a_conflict(self, shown: _Ran) -> None:
        assert shown.done.returncode == 1

    def test_it_stores_nothing(self, shown: _Ran) -> None:
        assert shown.store_bytes() == shown.before


_FIRST_BLOCK = {
    "added at google": [
        "Bravo (Errands): made a subtask on this machine, given a subtask at Google",
        "  ~ parent     this machine  Alpha",
        "               Google        (none)",
        "  + task       Google        Bravo Sub, under Bravo",
    ],
    "added here": [
        "Bravo (Errands): made a subtask at Google, given a subtask on this machine",
        "  ~ parent     this machine  (none)",
        "               Google        Alpha",
        "  + task       this machine  Bravo Sub, under Bravo",
    ],
    "moved at google": [
        "Bravo (Errands): made a subtask on this machine, given a subtask at Google",
        "  ~ parent     this machine  Alpha",
        "               Google        (none)",
        "  + task       Google        Charlie, under Bravo",
    ],
    "moved here": [
        "Bravo (Errands): made a subtask at Google, given a subtask on this machine",
        "  ~ parent     this machine  (none)",
        "               Google        Alpha",
        "  + task       this machine  Charlie, under Bravo",
    ],
}


@pytest.mark.xfail(strict=True, reason="B-0034")
class TestTheBlock:
    def test_it_shows_both_sides_and_names_the_subtask(self, shown: _Ran, name: str) -> None:
        assert shown.done.stdout.splitlines()[:-1] == _FIRST_BLOCK[name]


@pytest.mark.xfail(strict=True, reason="B-0034")
class TestASide:
    def test_it_stores_one_level_as_the_side_has_it(
        self, sided: _Ran, name: str, option: str
    ) -> None:
        case = _CASES[name]
        assert sided.outline() == (case.mine if option == "--mine" else case.theirs)

    def test_google_holds_what_the_store_holds_after_a_push(
        self, sided: _Ran, pushed: subprocess.CompletedProcess[str], name: str, option: str
    ) -> None:
        case = _CASES[name]
        outline = case.mine if option == "--mine" else case.theirs
        assert (sided.google_outline(), sided.outline()) == (outline, outline)

    def test_no_change_is_left_after_a_push(
        self, sided: _Ran, pushed: subprocess.CompletedProcess[str], name: str, option: str
    ) -> None:
        case = _CASES[name]
        status = sided.punch("status").stdout
        assert (pushed.returncode, status, sided.outline()) == (
            0,
            "No change since the last pull.\n",
            case.mine if option == "--mine" else case.theirs,
        )


@pytest.fixture(scope="class")
def chosen(
    tmp_path_factory: pytest.TempPathFactory, name: str, key: str
) -> Iterator[tuple[_Ran, bool]]:
    """The case after its one conflict was settled by the key in the view."""
    for ran in _ran(tmp_path_factory, _CASES[name], "pull"):
        drawn, status = run_view(
            ran.folder,
            (("1 conflict with Google waits", "c"), ("Conflict 1 of 1", key), ("Sync:", "q")),
        )
        yield ran, all(drawn) and status == 0


@pytest.fixture(scope="class")
def taken_back(
    tmp_path_factory: pytest.TempPathFactory, name: str, key: str
) -> Iterator[tuple[_Ran, bool]]:
    """The case after its one conflict was settled by the key in the view and u took that back."""
    for ran in _ran(tmp_path_factory, _CASES[name], "pull"):
        drawn, status = run_view(
            ran.folder,
            (
                ("1 conflict with Google waits", "c"),
                ("Conflict 1 of 1", key),
                ("Sync:", "u"),
                ("1 conflict with Google waits", "q"),
            ),
        )
        yield ran, all(drawn) and status == 0


@pytest.mark.xfail(strict=True, reason="B-0034")
class TestAKeyInThePanel:
    def test_the_store_holds_one_level_as_the_side_has_it(
        self, chosen: tuple[_Ran, bool], name: str, key: str
    ) -> None:
        ran, drawn = chosen
        case = _CASES[name]
        assert (drawn, ran.outline()) == (True, case.mine if key == "m" else case.theirs)

    def test_no_change_is_left_after_a_push(
        self, chosen: tuple[_Ran, bool], name: str, key: str
    ) -> None:
        ran, _ = chosen
        case = _CASES[name]
        push = ran.punch("push")
        assert (push.returncode, ran.punch("status").stdout, ran.google_outline()) == (
            0,
            "No change since the last pull.\n",
            case.mine if key == "m" else case.theirs,
        )


@pytest.mark.xfail(strict=True, reason="B-0034")
class TestAChoiceTakenBack:
    def test_u_leaves_the_store_as_it_was(self, taken_back: tuple[_Ran, bool]) -> None:
        ran, drawn = taken_back
        assert (drawn, ran.store_bytes()) == (True, ran.before)


# Two nestings that are each one level alone: a chain of three tasks, and two tasks each made the
# subtask of the other.
_CHAINS = {
    "a chain": _alpha_nested_at_google,
    "each under the other": _alpha_under_bravo_at_google,
}


@pytest.fixture(scope="class", params=list(_CHAINS))
def chained(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest, option: str
) -> Iterator[_Ran]:
    """Bravo nested here and a second nesting at Google, after a pull with one side."""
    case = _Case(_bravo_nested, _CHAINS[str(request.param)], ([], [], []), ([], [], []))
    yield from _ran(tmp_path_factory, case, "pull", option)


@pytest.mark.xfail(strict=True, reason="B-0034")
class TestTwoNestings:
    def test_the_push_is_sent_whole_and_no_change_is_left(self, chained: _Ran) -> None:
        push = chained.punch("push")
        assert (push.returncode, chained.punch("status").stdout) == (
            0,
            "No change since the last pull.\n",
        )


def _two_levels() -> Store:
    """The store punch 0.1.0 wrote after Bravo was nested here and given Bravo Sub at Google."""
    stored = _bravo_nested().lists[0]
    sub = _task("x", "Bravo Sub", "00000001", "b")
    read = Store((StoredList(stored.task_list, (*_TASKS["l1"], sub)),))
    base = pulled_store(Store(), read).lists[0].base
    return Store((StoredList(stored.task_list, (*stored.tasks, sub), base),))


@pytest.fixture(scope="class")
def broken(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Ran]:
    """A pull of the store of two levels, Google as it was at the pull that left it."""
    case = _Case(_two_levels, _subtask_added_at_google, ([], [], []), ([], [], []))
    yield from _ran(tmp_path_factory, case, "pull")


@pytest.mark.xfail(strict=True, reason="B-0034")
class TestAStoreThatHoldsTwoLevels:
    """A store as punch 0.1.0 left it after such a pull, Google as it was at that pull."""

    def test_a_pull_shows_it_as_a_conflict(self, broken: _Ran) -> None:
        assert broken.done.stdout.splitlines()[:1] == _FIRST_BLOCK["added at google"][:1]
