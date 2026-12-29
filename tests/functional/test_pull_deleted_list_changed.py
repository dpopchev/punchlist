"""The expected of B-0028: a status, a due date, notes or a place that Google changed in a task list
deleted here is shown as a conflict before a push deletes the task list.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file, its addresses pointed at the stand-in on the loopback of
`google_standin`. The task list Old is deleted here and one of its tasks is changed at Google, then
`punch pull` and `punch push` run. No test reaches Google or opens a browser.
"""

import json
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, Punch, list_path, machine, serving
from piped_view import run_view

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    with_removed_list,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

# The expected does not hold yet; the last Task of the item takes the mark away.
_not_yet = pytest.mark.xfail(strict=True, reason="B-0028: the change at Google is not seen")


def _task(task_id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ()
    )


_LISTS = {"l1": "Errands", "l2": "Old"}
_TASKS = {
    "l1": (_task("a", "Alpha", "00000010"),),
    "l2": (_task("f", "Foxtrot", "00000010"), _task("g", "Golf", "00000020")),
}
# Each change at Google: the task of Old it is made to, by its place, and the keys it is given.
_CHANGES: dict[str, tuple[int, dict[str, object]]] = {
    "a status": (0, {"status": "completed"}),
    "a due date": (0, {"due": "2027-01-15T00:00:00.000Z"}),
    "notes": (0, {"notes": "Two bags"}),
    "a move": (1, {"position": "00000005"}),
    "a new parent": (1, {"parent": "f"}),
}
_TITLES = ("Foxtrot", "Golf")
_WAY = "Old (task list): deleted on this machine and changed at Google"
_REFUSED = "Nothing pushed: Google holds 1 change not yet pulled. Run punch pull first.\n"
_NO_CHANGE = "No change since the last pull.\n"
_WAITS = "1 conflict with Google waits: c shows it."


def _deleted_here() -> Store:
    """The store of a pull with the task list Old deleted here since."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return with_removed_list(pulled_store(Store(), read), 1)


@dataclass
class _Machine:
    """A machine with Old deleted here, the stand-in it reaches, its folder and its `punch`."""

    google: Google
    folder: Path
    punch: Punch

    def store_text(self) -> str:
        """The text of the store file."""
        return (self.folder / "state" / "store.json").read_text(encoding="utf-8")

    def statuses(self) -> list[tuple[str, str]]:
        """The title and the status of each task the store holds in Old."""
        return [
            (task.title, task.status.value)
            for stored in store_from_text(self.store_text()).lists
            if stored.task_list.id == "l2"
            for task in stored.tasks
        ]


def _machine(
    factory: pytest.TempPathFactory, at_google: Callable[[Google], None]
) -> Iterator[_Machine]:
    """A machine with that store, the stand-in changed by `at_google` and serving until the end."""
    for google in serving(_LISTS, dict(_TASKS)):
        at_google(google)
        folder = factory.mktemp("deleted")
        yield _Machine(google, folder, machine(google, folder, _deleted_here()))


def _changed(name: str) -> Callable[[Google], None]:
    """The change of that name made at Google."""
    place, keys = _CHANGES[name]
    return lambda google: google.tasks["l2"][place].update(keys)


def _row(name: str) -> str:
    """The row of the task that the change of that name is made to."""
    return f"  ~ task       Google        {_TITLES[_CHANGES[name][0]]}"


def _block(name: str) -> list[str]:
    """The lines of the conflict of the change of that name."""
    return [_WAY, "  - task list  this machine  deleted", _row(name)]


@pytest.fixture(params=list(_CHANGES))
def name(request: pytest.FixtureRequest) -> str:
    """The name of one change at Google."""
    return str(request.param)


@pytest.fixture
def given(tmp_path_factory: pytest.TempPathFactory, name: str) -> Iterator[_Machine]:
    """The machine whose task list deleted here holds that change at Google."""
    yield from _machine(tmp_path_factory, _changed(name))


@pytest.fixture
def done(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Machine]:
    """The machine whose task list deleted here has Foxtrot marked done at Google."""
    yield from _machine(tmp_path_factory, _changed("a status"))


@pytest.fixture
def unchanged(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Machine]:
    """The machine whose task list deleted here Google did not change."""
    yield from _machine(tmp_path_factory, lambda google: None)


def _pulled(given: _Machine, *arguments: str) -> subprocess.CompletedProcess[str]:
    """The `punch pull` of the machine."""
    return given.punch("pull", *arguments)


def _chosen_in_the_view(given: _Machine, key: str) -> None:
    """Pull, then settle the one conflict in the view with that key and quit."""
    _pulled(given)
    run_view(given.folder, [(_WAITS, "c"), ("Conflict 1 of 1", key), ("Sync", "q")])


class TestAPullOfAChangeInATaskListDeletedHere:
    @_not_yet
    def test_it_shows_the_conflict(self, given: _Machine, name: str) -> None:
        assert _pulled(given).stdout.splitlines()[:-1] == _block(name)

    @_not_yet
    def test_it_ends_with_the_status_1(self, given: _Machine) -> None:
        assert _pulled(given).returncode == 1

    def test_it_stores_nothing(self, given: _Machine) -> None:
        before = given.store_text()
        _pulled(given)
        assert given.store_text() == before


class TestAPushBeforeThePull:
    @_not_yet
    def test_it_is_refused(self, given: _Machine) -> None:
        assert given.punch("push").stdout == _REFUSED

    @_not_yet
    def test_it_writes_nothing_at_google(self, given: _Machine) -> None:
        given.punch("push")
        assert given.google.writes_made() == []


class TestASideForTheConflict:
    @_not_yet
    def test_mine_says_it_kept_the_version_of_this_machine(self, done: _Machine) -> None:
        assert (
            "Kept the version of this machine for 1 task or task list changed on both sides."
        ) in _pulled(done, "--mine").stdout

    def test_mine_leaves_a_push_that_deletes_the_task_list(self, done: _Machine) -> None:
        _pulled(done, "--mine")
        done.punch("push")
        assert done.google.writes_made() == [("DELETE", list_path("l2"), None)]

    def test_after_mine_and_a_push_no_change_is_listed(self, done: _Machine) -> None:
        _pulled(done, "--mine")
        done.punch("push")
        assert done.punch("status").stdout == _NO_CHANGE

    @_not_yet
    def test_theirs_brings_the_task_list_back_as_google_holds_it(self, done: _Machine) -> None:
        _pulled(done, "--theirs")
        assert done.statuses() == [("Foxtrot", "completed"), ("Golf", "needsAction")]

    @_not_yet
    def test_theirs_leaves_a_push_that_writes_nothing(self, done: _Machine) -> None:
        _pulled(done, "--theirs")
        done.punch("push")
        assert done.google.writes_made() == []

    def test_after_theirs_and_a_push_no_change_is_listed(self, done: _Machine) -> None:
        _pulled(done, "--theirs")
        done.punch("push")
        assert done.punch("status").stdout == _NO_CHANGE


class TestTheConflictInTheView:
    @_not_yet
    def test_c_shows_it(self, done: _Machine) -> None:
        _pulled(done)
        drawn, _ = run_view(done.folder, [(_WAITS, "c"), (_row("a status"), "qq")])
        assert drawn == [True, True]

    def test_m_leaves_a_push_that_deletes_the_task_list(self, done: _Machine) -> None:
        _chosen_in_the_view(done, "m")
        done.punch("push")
        assert done.google.writes_made() == [("DELETE", list_path("l2"), None)]

    def test_after_m_and_a_push_no_change_is_listed(self, done: _Machine) -> None:
        _chosen_in_the_view(done, "m")
        done.punch("push")
        assert done.punch("status").stdout == _NO_CHANGE

    @_not_yet
    def test_t_brings_the_task_list_back(self, done: _Machine) -> None:
        _chosen_in_the_view(done, "t")
        assert done.statuses() == [("Foxtrot", "completed"), ("Golf", "needsAction")]

    @_not_yet
    def test_t_leaves_a_push_that_writes_nothing(self, done: _Machine) -> None:
        _chosen_in_the_view(done, "t")
        done.punch("push")
        assert done.google.writes_made() == []


class TestATaskListDeletedHereAndNotChanged:
    def test_a_push_deletes_it(self, unchanged: _Machine) -> None:
        unchanged.punch("push")
        assert unchanged.google.writes_made() == [("DELETE", list_path("l2"), None)]


def _as_version_0_1_0_wrote_it(given: _Machine) -> None:
    """Rewrite the store with the removed task list as version 0.1.0 wrote it, with no base."""
    document = json.loads(given.store_text())
    document["removed"] = [
        {"id": "l2", "tasks": 2, "title": "Old", "task_titles": ["Foxtrot", "Golf"]}
    ]
    (given.folder / "state" / "store.json").write_text(json.dumps(document), encoding="utf-8")


class TestAStoreWrittenByVersion010:
    def test_a_push_reads_it_and_deletes_the_task_list(self, unchanged: _Machine) -> None:
        _as_version_0_1_0_wrote_it(unchanged)
        unchanged.punch("push")
        assert unchanged.google.writes_made() == [("DELETE", list_path("l2"), None)]

    def test_a_title_changed_at_google_is_still_a_conflict(self, done: _Machine) -> None:
        _as_version_0_1_0_wrote_it(done)
        done.google.tasks["l2"][0]["title"] = "Foxtrot at Google"
        assert _pulled(done).returncode == 1
