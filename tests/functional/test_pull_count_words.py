"""The criterion of B-0026 and B-0042: the line punch pull prints for the task lists and tasks it
stores names one task list or one task in the singular, and every other count as it is.

Through the real command against the stand-in on the loopback of `google_standin`, over an
invented account and an invented store; no test reaches Google or opens a browser. A test the fix
of the bug makes pass is marked as an expected failure, strict, and that mark is taken off in the
Task that makes it pass.
"""

from pathlib import Path

import pytest
from google_standin import machine, serving

from punchlist.store import Store, store_from_text, store_to_text, with_removed_list
from punchlist.task import Task, TaskStatus

pytestmark = pytest.mark.functional


def _task(task_id: str, position: str) -> Task:
    """An invented open task."""
    return Task(
        task_id, f"Task {task_id}", "", TaskStatus.NEEDS_ACTION, None, None, "", None, position,
        False, (),
    )


def _pull_stdout(folder: Path, lists: dict[str, str], tasks: dict[str, tuple[Task, ...]]) -> str:
    """The stdout of the real `punch pull` against the stand-in holding the account given, the
    store of the folder being none yet."""
    printed: list[str] = []
    for google in serving(lists, tasks):
        printed.append(machine(google, folder, Store())("pull").stdout)
    return printed[0]


def _mine_last_line(folder: Path) -> str:
    """The last line of a `punch pull --mine` after a first pull stored two task lists of one task
    each, the second list deleted here and its task marked done at Google."""
    lists = {"l1": "list one", "l2": "list two"}
    tasks = {"l1": (_task("a", "00000010"),), "l2": (_task("b", "00000010"),)}
    last: list[str] = []
    for google in serving(lists, tasks):
        punch = machine(google, folder, Store())
        punch("pull")
        path = folder / "state" / "store.json"
        store = with_removed_list(store_from_text(path.read_text(encoding="utf-8")), 1)
        path.write_text(store_to_text(store), encoding="utf-8")
        google.tasks["l2"][0]["status"] = "completed"
        google.tasks["l2"][0]["completed"] = "2026-12-28T12:00:00.000Z"
        last.append(punch("pull", "--mine").stdout.splitlines()[-1])
    return last[0]


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="B-0026: the line says 1 task lists and 1 tasks",
)
def test_one_list_and_one_task_is_stored_in_the_singular(tmp_path: Path) -> None:
    lists = {"l1": "Errands"}
    tasks = {"l1": (_task("a", "00000010"),)}
    assert _pull_stdout(tmp_path, lists, tasks) == "Stored 1 task list and 1 task.\n"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="B-0026: the line says 1 task lists and 2 tasks",
)
def test_one_list_and_two_tasks_names_the_list_in_the_singular(tmp_path: Path) -> None:
    lists = {"l1": "Errands"}
    tasks = {"l1": (_task("a", "00000010"), _task("b", "00000020"))}
    assert _pull_stdout(tmp_path, lists, tasks) == "Stored 1 task list and 2 tasks.\n"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="B-0026: the line says 2 task lists and 1 tasks",
)
def test_two_lists_and_one_task_names_the_task_in_the_singular(tmp_path: Path) -> None:
    lists = {"l1": "Errands", "l2": "Later"}
    tasks = {"l1": (_task("a", "00000010"),), "l2": ()}
    assert _pull_stdout(tmp_path, lists, tasks) == "Stored 2 task lists and 1 task.\n"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="B-0026: the line says 1 task lists and 0 tasks",
)
def test_one_list_and_no_task_names_the_list_in_the_singular(tmp_path: Path) -> None:
    lists = {"l1": "Errands"}
    tasks = {"l1": ()}
    assert _pull_stdout(tmp_path, lists, tasks) == "Stored 1 task list and 0 tasks.\n"


def test_no_list_and_no_task_keeps_the_plural(tmp_path: Path) -> None:
    assert _pull_stdout(tmp_path, {}, {}) == "Stored 0 task lists and 0 tasks.\n"


def test_two_lists_and_two_tasks_keeps_the_plural(tmp_path: Path) -> None:
    lists = {"l1": "Errands", "l2": "Later"}
    tasks = {"l1": (_task("a", "00000010"),), "l2": (_task("b", "00000010"),)}
    assert _pull_stdout(tmp_path, lists, tasks) == "Stored 2 task lists and 2 tasks.\n"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="B-0042: the kept line says 1 task lists and 1 tasks",
)
def test_mine_keeping_two_changes_names_the_list_and_task_in_the_singular(
    tmp_path: Path,
) -> None:
    assert (
        _mine_last_line(tmp_path)
        == "Stored 1 task list and 1 task, keeping 2 changes made on this machine."
    )
