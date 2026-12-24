"""The real gtasks command meeting a setting that cannot be read.

The command runs in a subprocess with HOME, XDG_CONFIG_HOME, the working folder and every path
inside tmp_path. The settings are read before anything else, so the command stops with its one
line before it reads the client file, visits an address or opens a browser; no file here sets
open_browser to true, and no run gives --browser.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge


def _login(
    folder: Path, variable: tuple[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "xdg"),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "state" / "store.json"),
    }
    if variable is not None:
        env[variable[0]] = variable[1]
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main(['login'])"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class TestAFileOfTheUserThatIsNoToml:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        return _write(tmp_path / "xdg" / "punchlist" / "config.toml", "log_level = \n")

    @pytest.fixture
    def ran(self, tmp_path: Path, path: Path) -> subprocess.CompletedProcess[str]:
        return _login(tmp_path)

    def test_stdout_starts_with_the_file_and_the_reason(
        self, ran: subprocess.CompletedProcess[str], path: Path
    ) -> None:
        assert ran.stdout.startswith(f"{path}: not valid TOML: ")

    def test_stdout_holds_nothing_else(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert len(ran.stdout.splitlines()) == 1

    def test_stderr_holds_no_traceback(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.stderr == ""

    def test_the_exit_status_is_one(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1


class TestAValueOfTheWrongTypeInTheFileOfTheUser:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        return _write(tmp_path / "xdg" / "punchlist" / "config.toml", 'open_browser = "maybe"\n')

    @pytest.fixture
    def ran(self, tmp_path: Path, path: Path) -> subprocess.CompletedProcess[str]:
        return _login(tmp_path)

    def test_stdout_starts_with_the_file_and_the_setting(
        self, ran: subprocess.CompletedProcess[str], path: Path
    ) -> None:
        assert ran.stdout.startswith(f"{path}: the setting open_browser cannot be read: ")

    def test_stderr_holds_no_traceback(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.stderr == ""

    def test_the_exit_status_is_one(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1


class TestAValueOfTheWrongTypeInAVariable:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        return _login(tmp_path, ("PUNCHLIST_LOGIN_WAIT_SECONDS", "soon"))

    def test_stdout_starts_with_the_variable_and_the_setting(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout.startswith(
            "PUNCHLIST_LOGIN_WAIT_SECONDS: the setting login_wait_seconds cannot be read: "
        )

    def test_stderr_holds_no_traceback(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.stderr == ""

    def test_the_exit_status_is_one(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1


class TestTheLocalFileOfTheWorkingFolder:
    def test_a_file_that_is_no_toml_is_named_by_its_path(self, tmp_path: Path) -> None:
        _write(tmp_path / "local" / "config.toml", "open_browser = \n")
        assert _login(tmp_path).stdout.startswith("local/config.toml: not valid TOML: ")

    def test_a_value_of_the_wrong_type_is_named_by_its_path(self, tmp_path: Path) -> None:
        _write(tmp_path / "local" / "config.toml", "log_level = 3\n")
        assert _login(tmp_path).stdout.startswith(
            "local/config.toml: the setting log_level cannot be read: "
        )

    def test_the_exit_status_is_one(self, tmp_path: Path) -> None:
        _write(tmp_path / "local" / "config.toml", "open_browser = \n")
        assert _login(tmp_path).returncode == 1


class TestNothingElseIsDone:
    def test_no_state_folder_is_made(self, tmp_path: Path) -> None:
        _write(tmp_path / "xdg" / "punchlist" / "config.toml", 'open_browser = "maybe"\n')
        _login(tmp_path)
        assert not (tmp_path / "state").exists()
