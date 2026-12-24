"""The real punch command at its first run: the demo is written and shown, and kept.

The command runs in a subprocess with HOME, both XDG folders and every path inside tmp_path; it
has no address to reach and opens no browser. Textual sends its frame to stderr when stdout is
piped. Invented data throughout.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.demo import demo_store
from punchlist.store import Store, load_store, store_to_text, write_store_text
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge


def _punch(
    folder: Path, *args: str, keys: str = "q", store: Path | None = None
) -> subprocess.CompletedProcess[str]:
    store = store or folder / "state" / "store.json"
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "xdg"),
        "XDG_STATE_HOME": str(folder / "xdgstate"),
        "XDG_DATA_HOME": str(folder / "xdgdata"),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(store),
    }
    return subprocess.run(
        [sys.executable, "-c", f"from punchlist.cli import main; main({list(args)!r})"],
        cwd=folder,
        env=env,
        input=keys,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _text(path: Path) -> str:
    """The text of the file, empty when there is none."""
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _store(folder: Path) -> Path:
    return folder / "state" / "store.json"


class TestTheFirstRun:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        return _punch(tmp_path)

    def test_the_exit_status_is_0(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 0

    def test_stdout_is_empty(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.stdout == ""

    def test_the_view_draws_the_first_task_list_of_the_demo(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert "Start here" in ran.stderr

    def test_the_view_draws_the_first_step_of_the_tour(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert "Press l: go right" in ran.stderr

    def test_the_store_file_holds_the_demo(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert load_store(_store(tmp_path), read_text=read_text_file) == demo_store()


class TestTheSecondRun:
    def test_it_shows_the_demo_again(self, tmp_path: Path) -> None:
        _punch(tmp_path)
        assert "Start here" in _punch(tmp_path).stderr

    def test_it_leaves_the_store_file_holding_the_demo_as_it_was(self, tmp_path: Path) -> None:
        _punch(tmp_path)
        _punch(tmp_path)
        assert _text(_store(tmp_path)) == store_to_text(demo_store())


class TestTheOrderOfTheDemoIsKeptLikeAnyOther:
    def test_a_task_list_moved_by_capital_j_is_the_first_of_the_next_run(
        self, tmp_path: Path
    ) -> None:
        _punch(tmp_path, keys="Jq")
        titles = [
            s.task_list.title for s in load_store(_store(tmp_path), read_text=read_text_file).lists
        ]
        assert titles[:2] == ["Arrange", "Start here"]


class TestAStoreFileThatExistsIsNeverGivenTheDemo:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        write_store_text(_store(tmp_path), store_to_text(Store()))
        return _punch(tmp_path)

    def test_the_exit_status_is_0(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 0

    def test_the_view_draws_no_task_list_of_the_demo(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert "Start here" not in ran.stderr

    def test_the_store_file_holds_no_task_list_still(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert load_store(_store(tmp_path), read_text=read_text_file) == Store()


class TestADemoThatCannotBeWritten:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        folder = tmp_path / "closed"
        folder.mkdir()
        folder.chmod(0o500)
        try:
            return _punch(tmp_path, store=folder / "store.json")
        finally:
            folder.chmod(0o700)

    pytestmark = pytest.mark.skipif(os.geteuid() == 0, reason="root may write in any folder")

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_stdout_is_the_line_the_demo_could_not_be_written(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout.startswith("The demo could not be written: ")

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr

    def test_no_store_file_is_made(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert not (tmp_path / "closed" / "store.json").exists()


class TestPullLoginAndLogoutWriteNoStoreFile:
    """Guards: with no token and no client file each ends with its line and writes no store."""

    def test_punch_pull_with_no_login(self, tmp_path: Path) -> None:
        _punch(tmp_path, "pull")
        assert not _store(tmp_path).exists()

    def test_punch_login_with_no_client_file(self, tmp_path: Path) -> None:
        _punch(tmp_path, "login")
        assert not _store(tmp_path).exists()

    def test_punch_logout_with_no_login(self, tmp_path: Path) -> None:
        _punch(tmp_path, "logout")
        assert not _store(tmp_path).exists()
