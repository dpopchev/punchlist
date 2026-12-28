"""The criterion of the setup steps: punch login with no client file prints them, then ends.

The real command runs in a subprocess with HOME, XDG_CONFIG_HOME, XDG_STATE_HOME and the working
folder all inside tmp_path, and no variable for a path. It stops at the missing client file before
any request and opens no browser: no run gives --browser, and no file sets open_browser.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.client import setup_steps

pytestmark = pytest.mark.functional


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


def test_the_printed_lines_are_the_setup_steps(
    ran: subprocess.CompletedProcess[str], tmp_path: Path
) -> None:
    client = tmp_path / "config" / "punchlist" / "client.json"
    assert ran.stdout.splitlines() == setup_steps(client)


def test_the_six_steps_are_printed_in_order(ran: subprocess.CompletedProcess[str]) -> None:
    lines = ran.stdout.splitlines()
    numbers = [line.split(" ")[0] for line in lines if line[:1].isdigit()]
    assert numbers == ["1.", "2.", "3.", "4.", "5.", "6."]


def test_the_closing_line_about_the_test_users_is_printed(
    ran: subprocess.CompletedProcess[str],
) -> None:
    assert "only the listed test users can sign in;" in " ".join(ran.stdout.split())


def test_the_closing_line_about_access_denied_is_printed(
    ran: subprocess.CompletedProcess[str],
) -> None:
    assert 'Google answers any other account with "access denied".' in " ".join(ran.stdout.split())


def test_the_closing_line_about_seven_days_is_printed(
    ran: subprocess.CompletedProcess[str],
) -> None:
    assert "Google asks for the login again after seven days." in ran.stdout.splitlines()


def test_the_exit_status_is_one(ran: subprocess.CompletedProcess[str]) -> None:
    assert ran.returncode == 1
