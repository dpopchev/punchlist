"""The real punch command given a word that is no value of show_completed: one line, exit status 1.

The command runs in a subprocess with HOME, the XDG folders and every path inside tmp_path; it has
no address to reach and opens no browser. Invented values throughout. The settings are read before
any subcommand, so the command is run with no argument (the view) and with --help only.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge

_BAD_VALUE = "PUNCHLIST_SHOW_COMPLETED: the setting show_completed cannot be read: "


def _punch(folder: Path, argv: list[str], **variables: str) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "xdg"),
        "XDG_STATE_HOME": str(folder / "xdgstate"),
        "XDG_DATA_HOME": str(folder / "xdgdata"),
        "PUNCHLIST_CLIENT_PATH": str(folder / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "store.json"),
        **variables,
    }
    return subprocess.run(
        [sys.executable, "-c", f"from punchlist.cli import main; main({argv!r})"],
        cwd=folder,
        env=env,
        input="",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


class TestTheViewWithAWordThatIsNoValue:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        return _punch(tmp_path, [], PUNCHLIST_SHOW_COMPLETED="maybe")

    def test_stdout_starts_with_the_line_naming_the_variable(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout.startswith(_BAD_VALUE)

    def test_stdout_is_one_line(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.stdout.count("\n") == 1

    def test_stderr_holds_no_traceback(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert "Traceback" not in ran.stderr

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_store_file_is_written(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert not (tmp_path / "store.json").exists()


class TestTheHelpWithAWordThatIsNoValue:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        return _punch(tmp_path, ["--help"], PUNCHLIST_SHOW_COMPLETED="maybe")

    def test_stdout_starts_with_the_line_naming_the_variable(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout.startswith(_BAD_VALUE)

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1


class TestAConfigFileWithAWordThatIsNoValue:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        path = tmp_path / "xdg" / "punchlist" / "config.toml"
        path.parent.mkdir(parents=True)
        path.write_text('show_completed = "maybe"\n', encoding="utf-8")
        return path

    @pytest.fixture
    def ran(self, tmp_path: Path, path: Path) -> subprocess.CompletedProcess[str]:
        return _punch(tmp_path, [])

    def test_stdout_starts_with_the_path_of_the_file(
        self, path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout.startswith(f"{path}: the setting show_completed cannot be read: ")

    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    def test_no_store_file_is_written(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert not (tmp_path / "store.json").exists()
