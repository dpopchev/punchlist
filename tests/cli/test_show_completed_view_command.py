"""The real punch command gives the setting show_completed to the view: which rows x reaches.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path;
it has no address to reach and opens no browser. Textual reads its keys from the piped stdin. The
keys l, j, j and x tell the two values apart in the store file: with true the third row is a
completed task Google marks hidden and x opens it, with false the column holds two rows, j stays
on the last and x marks it done.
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


def _task(id: str, position: str, *, done: bool = False, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, hidden, ())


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
    """Write a store of one task list: two open tasks, a completed one Google marks hidden and
    a completed one."""
    tasks = (
        _task("a", "1"),
        _task("b", "2"),
        _task("c", "3", done=True, hidden=True),
        _task("d", "4", done=True),
    )
    write_store_text(
        _store_path(folder), store_to_text(Store((StoredList(TaskList("l1", "Trips", ""), tasks),)))
    )


def _done(folder: Path) -> list[str]:
    """The ids of the completed tasks the store file holds."""
    store = load_store(_store_path(folder), read_text=read_text_file)
    return [task.id for task in store.lists[0].tasks if task.status is TaskStatus.COMPLETED]


class TestWithTheShippedDefault:
    def test_x_on_the_third_row_opens_the_completed_task_google_marks_hidden(
        self, tmp_path: Path
    ) -> None:
        _held(tmp_path)
        _punch(tmp_path, "ljjxq")
        assert _done(tmp_path) == ["d"]


class TestWithTrueInTheVariable:
    def test_x_on_the_third_row_opens_the_completed_task_google_marks_hidden(
        self, tmp_path: Path
    ) -> None:
        _held(tmp_path)
        _punch(tmp_path, "ljjxq", PUNCHLIST_SHOW_COMPLETED="true")
        assert _done(tmp_path) == ["d"]


class TestWithFalseInTheVariable:
    def test_x_on_the_last_row_marks_the_second_open_task(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "ljjxq", PUNCHLIST_SHOW_COMPLETED="false")
        assert _done(tmp_path) == ["b", "c", "d"]


class TestWithFalseInTheFileOfTheUser:
    def test_x_on_the_last_row_marks_the_second_open_task(self, tmp_path: Path) -> None:
        _held(tmp_path)
        config = tmp_path / ".config" / "punchlist" / "config.toml"
        config.parent.mkdir(parents=True)
        config.write_text("show_completed = false\n", encoding="utf-8")
        _punch(tmp_path, "ljjxq")
        assert _done(tmp_path) == ["b", "c", "d"]
