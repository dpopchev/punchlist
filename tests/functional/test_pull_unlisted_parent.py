"""The criterion of B-0035: punch pull keeps a change made to a task whose parent Google does not
list, with no conflict shown.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`. A change here is made the way the view
makes it, with the functions of the store, and a change at Google is made in what the stand-in
holds before the command runs. Each scenario runs once per class. No test reaches Google or opens a
browser.
"""

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pytest
from google_standin import Google, machine, serving

from punchlist.store import Store, StoredList, pulled_store, store_from_text, with_retitled_task
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(task_id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


# The parent of Orphan, `lost`, is a task the task list does not list.
_TASKS = (_task("a", "Alpha", "00000010"), _task("o", "Orphan", "00000020", "lost"))


def _changed_here() -> Store:
    """The pulled store with Orphan retitled."""
    read = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),))
    store = pulled_store(Store(), read)
    row = [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index("o")
    return with_retitled_task(store, 0, row, "Orphan here")


def _retitled_at_google(task_id: str, title: str) -> Callable[[Google], None]:
    def change(google: Google) -> None:
        next(task for task in google.tasks["l1"] if task["id"] == task_id)["title"] = title

    return change


def _unchanged(google: Google) -> None:
    """Google holds what the last pull stored."""


@dataclass
class _Run:
    """A `punch pull`, the tasks the store holds after it, the `punch push` after it and the
    method and the body of each write the push sent."""

    pull: subprocess.CompletedProcess[str]
    tasks: dict[str, tuple[str, str | None]]
    push: subprocess.CompletedProcess[str]
    writes: list[tuple[str, object]]


def _run(factory: pytest.TempPathFactory, at_google: Callable[[Google], None]) -> Iterator[_Run]:
    for google in serving({"l1": "Errands"}, {"l1": _TASKS}):
        at_google(google)
        folder = factory.mktemp("unlisted")
        punch = machine(google, folder, _changed_here())
        pull = punch("pull")
        text = (folder / "state" / "store.json").read_text(encoding="utf-8")
        tasks = {
            task.id: (task.title, task.parent) for task in store_from_text(text).lists[0].tasks
        }
        count = len(google.requests)
        push = punch("push")
        sent = google.requests[count:]
        writes = [(method, body) for method, _, body in sent if method != "GET"]
        yield _Run(pull, tasks, push, writes)


@pytest.fixture(scope="class")
def beside(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Alpha retitled at Google while Orphan was retitled here."""
    yield from _run(tmp_path_factory, _retitled_at_google("a", "Alpha there"))


@pytest.fixture(scope="class")
def alone(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Orphan retitled here and nothing changed at Google."""
    yield from _run(tmp_path_factory, _unchanged)


@pytest.fixture(scope="class")
def both(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """Orphan retitled here and at Google."""
    yield from _run(tmp_path_factory, _retitled_at_google("o", "Orphan there"))


@pytest.mark.xfail(strict=True, reason="B-0035")
class TestAnotherTaskChangedAtGoogle:
    def test_the_pull_says_it_kept_the_change_made_here(self, beside: _Run) -> None:
        assert beside.pull.stdout == (
            "Stored 1 task list and 2 tasks, keeping 1 change made on this machine.\n"
        )

    def test_the_pull_ends_with_the_status_0(self, beside: _Run) -> None:
        assert beside.pull.returncode == 0

    def test_the_change_of_google_is_stored(self, beside: _Run) -> None:
        assert beside.tasks["a"] == ("Alpha there", None)

    def test_the_push_after_it_sends_the_title_alone(self, beside: _Run) -> None:
        assert beside.writes == [("PATCH", {"title": "Orphan here"})]


@pytest.mark.xfail(strict=True, reason="B-0035")
class TestNothingChangedAtGoogle:
    def test_the_pull_says_nothing_is_new(self, alone: _Run) -> None:
        assert alone.pull.stdout == (
            "Nothing new at Google since the last pull; 1 change made on this machine is kept.\n"
        )

    def test_the_pull_ends_with_the_status_0(self, alone: _Run) -> None:
        assert alone.pull.returncode == 0


class TestTheTaskAfterThatPull:
    def test_it_keeps_its_title_and_its_parent(self, beside: _Run) -> None:
        assert beside.tasks["o"] == ("Orphan here", "lost")


class TestTheTaskChangedOnBothSides:
    def test_it_is_a_conflict_of_a_task_changed_on_both_sides(self, both: _Run) -> None:
        assert both.pull.stdout.startswith(
            "Orphan (Errands): changed on this machine and at Google\n"
        )

    def test_the_push_after_it_is_refused(self, both: _Run) -> None:
        assert both.push.returncode == 1
