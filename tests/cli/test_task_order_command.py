"""The real punch command moves a task with J and K and keeps the order in its store file.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path;
it has no address to reach and opens no browser. Textual reads its keys from the piped stdin.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.outline import outline_tasks
from punchlist.store import Store, StoredList, load_store, store_to_text, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


def _store_path(folder: Path) -> Path:
    """The store file of the run."""
    return folder / "state" / "store.json"


def _punch(folder: Path, keys: str) -> subprocess.CompletedProcess[str]:
    """Run punch with no argument over the store of the folder and press the keys."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(_store_path(folder)),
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
    """Write a store of one task list of three tasks, the first with two subtasks."""
    tasks = (
        _task("plan", "1"),
        _task("hotel", "1", "plan"),
        _task("tickets", "2", "plan"),
        _task("pack", "2"),
        _task("post", "3"),
    )
    store = Store((StoredList(TaskList("l1", "Trips", ""), tasks),))
    write_store_text(_store_path(folder), store_to_text(store))


def _drawn(folder: Path) -> list[str]:
    """The ids of the tasks the store file holds, in the order of the rows of the column."""
    store = load_store(_store_path(folder), read_text=read_text_file)
    return [task.id for task in outline_tasks(store.lists[0].tasks)]


class TestJThenQ:
    def test_the_store_file_holds_the_task_one_place_down_with_its_subtasks(
        self, tmp_path: Path
    ) -> None:
        _held(tmp_path)
        _punch(tmp_path, "lJq")
        assert _drawn(tmp_path) == ["pack", "plan", "hotel", "tickets", "post"]

    def test_the_exit_status_is_0(self, tmp_path: Path) -> None:
        _held(tmp_path)
        assert _punch(tmp_path, "lJq").returncode == 0


class TestJThenKThenQ:
    def test_the_store_file_holds_the_first_order_again(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "lJKq")
        assert _drawn(tmp_path) == ["plan", "hotel", "tickets", "pack", "post"]


class TestAnotherRunAfterJ:
    def test_the_view_draws_the_moved_order(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "lJq")
        assert "[ ] pack" in _punch(tmp_path, "lq").stderr.split("[ ] plan")[0]


class TestKOnTheFirstTask:
    def test_the_store_file_is_kept_as_it_was(self, tmp_path: Path) -> None:
        _held(tmp_path)
        before = _store_path(tmp_path).stat().st_mtime_ns
        _punch(tmp_path, "lKq")
        assert _store_path(tmp_path).stat().st_mtime_ns == before
