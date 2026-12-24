"""The real gtasks command over a store that cannot be read: no Traceback, exit status 1.

The command runs in a subprocess with HOME, both XDG folders and every path inside tmp_path; it
has no address to reach and opens no browser. Invented data throughout.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge


def _gtasks(folder: Path) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "xdg"),
        "XDG_STATE_HOME": str(folder / "xdgstate"),
        "GTASKS_CLIENT_PATH": str(folder / "client.json"),
        "GTASKS_TOKEN_PATH": str(folder / "token.json"),
        "GTASKS_STORE_PATH": str(folder / "store.json"),
    }
    return subprocess.run(
        [sys.executable, "-c", "from gtasks.cli import main; main([])"],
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

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr


class TestWithAStoreFileOfBytesThatAreNoText:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        (tmp_path / "store.json").write_bytes(b"\xff")
        return _gtasks(tmp_path)

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_traceback_is_printed(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr
