"""The real punch command gives the setting after_done to the view: where x leaves the selection.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path;
it has no address to reach and opens no browser. Textual reads its keys from the piped stdin. Two
presses of x on the first row tell the two values apart in the store file: with stay the second
one marks the task that took the row, with follow it opens the first task again.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.store import Store, StoredList, load_store, store_to_text, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


def _store_path(folder: Path) -> Path:
    """The store file of the run."""
    return folder / "state" / "store.json"


def _punch(folder: Path, keys: str, **variables: str) -> subprocess.CompletedProcess[str]:
    """Run punch with no argument over the store of the folder and press the keys."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(_store_path(folder)),
        **variables,
    }
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main([])"],
        cwd=folder,
        env=env,
        input=keys,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _held(folder: Path) -> None:
    """Write a store of one task list of three open tasks."""
    tasks = (_task("a", "1"), _task("b", "2"), _task("c", "3"))
    write_store_text(
        _store_path(folder), store_to_text(Store((StoredList(TaskList("l1", "Trips", ""), tasks),)))
    )


def _done(folder: Path) -> list[str]:
    """The ids of the completed tasks the store file holds."""
    store = load_store(_store_path(folder), read_text=read_text_file)
    return [task.id for task in store.lists[0].tasks if task.status is TaskStatus.COMPLETED]


class TestWithTheShippedDefault:
    def test_two_presses_of_x_mark_two_tasks(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "lxxq")
        assert _done(tmp_path) == ["a", "b"]


class TestWithStayInTheVariable:
    def test_two_presses_of_x_mark_two_tasks(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "lxxq", PUNCHLIST_AFTER_DONE="stay")
        assert _done(tmp_path) == ["a", "b"]


class TestWithFollowInTheVariable:
    def test_two_presses_of_x_mark_and_open_the_same_task(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "lxxq", PUNCHLIST_AFTER_DONE="follow")
        assert _done(tmp_path) == []

    def test_one_press_of_x_marks_the_first_task(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "lxq", PUNCHLIST_AFTER_DONE="follow")
        assert _done(tmp_path) == ["a"]
