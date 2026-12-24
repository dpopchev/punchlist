"""The real gtasks login command, run only up to the missing client file.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path;
it stops at the missing client file before any request and opens no browser.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge


def _login(folder: Path) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "state" / "store.json"),
    }
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main(['login'])"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


class TestTheRealCommandWithNoClientFile:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        return _login(tmp_path)

    def test_the_steps_to_make_a_client_are_on_stdout(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert "console.cloud.google.com" in ran.stdout

    def test_the_exit_status_is_one(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1
