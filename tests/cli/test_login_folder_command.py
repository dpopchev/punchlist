"""The real gtasks login command finding the client file under the config folder of the user.

The command runs in a subprocess with HOME, XDG_CONFIG_HOME, XDG_STATE_HOME and the working folder
all inside tmp_path, and no variable for a path. It stops at the missing client file before any
request and opens no browser: no run gives --browser, and no file sets open_browser.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge


@pytest.fixture
def ran(tmp_path: Path) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(tmp_path / "home"),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
    }
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main(['login'])"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_the_steps_name_the_client_file_under_the_config_folder(
    ran: subprocess.CompletedProcess[str], tmp_path: Path
) -> None:
    assert f"6. Save the file at {tmp_path / 'config' / 'punchlist' / 'client.json'}" in ran.stdout


def test_the_exit_status_is_one(ran: subprocess.CompletedProcess[str]) -> None:
    assert ran.returncode == 1
