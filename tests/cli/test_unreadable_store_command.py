"""The real gtasks command over a store that cannot be read: no Traceback, exit status 1.

The command runs in a subprocess with HOME, both XDG folders and every path inside tmp_path; it
has no address to reach and opens no browser. Invented data throughout.
"""

import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge

_NOT_TEXT_LINE = (
    "The store could not be read: its file holds bytes that are no UTF-8 text. "
    "Run gtasks pull to write it again."
)


def _folder_line(store: Path) -> str:
    return (
        f"The store could not be read: a folder is at its path, {store}. Remove or move the folder."
    )


def _not_readable_line(store: Path) -> str:
    return (
        f"The store could not be read: its file may not be read, {store}. "
        "Check the permissions of that path."
    )


def _cannot_open_line(store: Path) -> str:
    return (
        f"The store could not be read: its file cannot be opened, {store}. "
        "Check what is at that path and the folders above it."
    )


def _gtasks(folder: Path, store: Path | None = None) -> subprocess.CompletedProcess[str]:
    if store is None:
        store = folder / "store.json"
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "xdg"),
        "XDG_STATE_HOME": str(folder / "xdgstate"),
        "PUNCHLIST_CLIENT_PATH": str(folder / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "token.json"),
        "PUNCHLIST_STORE_PATH": str(store),
    }
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main([])"],
        cwd=folder,
        env=env,
        input="",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


class TestWithAFolderAtTheStorePath:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        (tmp_path / "store.json").mkdir()
        return _gtasks(tmp_path)

    def test_stdout_is_the_line_naming_the_folder(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout == _folder_line(tmp_path / "store.json") + "\n"

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr


@pytest.mark.skipif(
    os.geteuid() == 0, reason="root reads a file of mode 000, so the denial cannot happen"
)
class TestWithAStoreFileThatMayNotBeRead:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[subprocess.CompletedProcess[str]]:
        store = tmp_path / "store.json"
        store.write_text("{}", encoding="utf-8")
        os.chmod(store, 0o000)
        try:
            yield _gtasks(tmp_path)
        finally:
            os.chmod(store, 0o600)

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr

    def test_stdout_is_the_line_naming_the_file(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout == _not_readable_line(tmp_path / "store.json") + "\n"


class TestWithAStoreFileOfBytesThatAreNoText:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        (tmp_path / "store.json").write_bytes(b"\xff")
        return _gtasks(tmp_path)

    def test_stdout_is_the_line_the_bytes_are_no_text(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout == _NOT_TEXT_LINE + "\n"

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr


class TestCannotOpenALinkToItself:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        store = tmp_path / "store.json"
        os.symlink(store, store)
        return _gtasks(tmp_path, store)

    def test_stdout_is_the_line_naming_the_path(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout == _cannot_open_line(tmp_path / "store.json") + "\n"

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1


class TestCannotOpenAPathUnderAFile:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        (tmp_path / "state").write_text("not a folder", encoding="utf-8")
        return _gtasks(tmp_path, tmp_path / "state" / "store.json")

    def test_stdout_is_the_line_naming_the_path(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout == _cannot_open_line(tmp_path / "state" / "store.json") + "\n"

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1
