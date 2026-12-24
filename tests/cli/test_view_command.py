"""The real punch command with no argument: the view of the store, empty with no store file.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path;
it has no address to reach and opens no browser. Textual sends its frame to stderr when stdout
is piped.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.overview import STORE_NOT_READ
from punchlist.store import Store, StoredList, store_to_text, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.edge

_TITLE = "Groceries"
_TASK = "Buy oat milk"
_NOTES = "Ask for the barista blend"
_NOT_A_STORE = "this text is not a store\n"


def _punch(folder: Path, keys: str) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "state" / "store.json"),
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


class TestWithNoStoreFile:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        return _punch(tmp_path, "q")

    def test_the_exit_status_is_0(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 0

    def test_stdout_is_empty(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.stdout == ""

    def test_the_view_says_no_sync_is_set_up(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Local only: no sync is set up." in ran.stderr

    def test_no_store_file_is_written(self, tmp_path: Path) -> None:
        _punch(tmp_path, "q")
        assert not (tmp_path / "state" / "store.json").exists()


class TestWithNoStoreFileAndATokenFile:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        (tmp_path / "state").mkdir()
        (tmp_path / "state" / "token.json").write_text("invented, never read", encoding="utf-8")
        return _punch(tmp_path, "q")

    def test_the_exit_status_is_0(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 0

    def test_the_view_names_google_tasks_as_the_sync(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert "Sync: Google Tasks." in ran.stderr


class TestWithAStoreFileThatHoldsNoStore:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        store = tmp_path / "state" / "store.json"
        store.parent.mkdir(parents=True)
        store.write_text(_NOT_A_STORE, encoding="utf-8")
        return _punch(tmp_path, "")

    def test_stdout_is_the_line_the_store_could_not_be_read(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout == STORE_NOT_READ + "\n"

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr

    def test_the_store_file_is_kept_as_it_was(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert (tmp_path / "state" / "store.json").read_text(encoding="utf-8") == _NOT_A_STORE


class TestWithAStoreFileAndTheKeyQ:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        task = Task(
            "t1", _TASK, _NOTES, TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ()
        )
        store = Store((StoredList(TaskList("l1", _TITLE, ""), (task,)),))
        write_store_text(tmp_path / "state" / "store.json", store_to_text(store))
        return _punch(tmp_path, "q")

    def test_the_exit_status_is_0(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 0

    def test_the_title_of_the_task_list_is_in_what_the_app_drew(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert _TITLE in ran.stderr

    def test_the_title_of_the_task_is_in_what_the_app_drew(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert _TASK in ran.stderr

    def test_the_notes_of_the_task_are_in_what_the_app_drew(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert _NOTES in ran.stderr


def _punch_with_a_store(folder: Path, *, token: bool) -> subprocess.CompletedProcess[str]:
    """Run punch over a stored task list, with or without an invented token file, and press q."""
    store = Store((StoredList(TaskList("l1", _TITLE, ""), ()),))
    write_store_text(folder / "state" / "store.json", store_to_text(store))
    if token:
        (folder / "state" / "token.json").write_text("invented, never read", encoding="utf-8")
    return _punch(folder, "q")


class TestTheSyncLineOfTheRealCommand:
    def test_with_no_token_file_the_view_says_no_sync_is_set_up(self, tmp_path: Path) -> None:
        assert "Local only: no sync is set up." in _punch_with_a_store(tmp_path, token=False).stderr

    def test_with_a_token_file_the_view_names_google_tasks(self, tmp_path: Path) -> None:
        assert "Sync: Google Tasks." in _punch_with_a_store(tmp_path, token=True).stderr
