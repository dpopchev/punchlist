"""The real gtasks login command reading the config file of the user.

The command runs in a subprocess with HOME and every path inside tmp_path and no XDG_CONFIG_HOME.
It binds one port of 127.0.0.1, visits no address and opens no browser: the file never sets
open_browser, so the wait for the redirect runs out.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge

_CLIENT = {
    "installed": {
        "client_id": "id-1",
        "client_secret": "secret-1",
        "auth_uri": "http://127.0.0.1:9/auth",
        "token_uri": "http://127.0.0.1:9/token",
    }
}


def _login(folder: Path, wait_variable: str | None) -> subprocess.CompletedProcess[str]:
    (folder / "config").mkdir()
    (folder / "config" / "client.json").write_text(json.dumps(_CLIENT), encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "state" / "store.json"),
    }
    if wait_variable is not None:
        env["PUNCHLIST_LOGIN_WAIT_SECONDS"] = wait_variable
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main(['login'])"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def _write_user_file(folder: Path, seconds: int) -> None:
    (folder / ".config" / "punchlist").mkdir(parents=True)
    (folder / ".config" / "punchlist" / "config.toml").write_text(
        f"login_wait_seconds = {seconds}\n", encoding="utf-8"
    )


class TestTheWaitWrittenInTheFileOfTheUser:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        _write_user_file(tmp_path, 1)
        return _login(tmp_path, None)

    def test_stdout_names_the_wait_of_the_file(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "no redirect arrived within 1 seconds" in ran.stdout

    def test_the_exit_status_is_one(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1


class TestTheEnvironmentBeatsTheFile:
    def test_stdout_names_the_wait_of_the_variable(self, tmp_path: Path) -> None:
        _write_user_file(tmp_path, 600)
        ran = _login(tmp_path, "2")
        assert "no redirect arrived within 2 seconds" in ran.stdout
