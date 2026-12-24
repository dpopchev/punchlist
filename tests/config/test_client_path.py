"""The client file is found in the folder punchlist under the config folder of the user.

Hermetic: the working folder, HOME and XDG_CONFIG_HOME are all under tmp_path, so no file of a
real user is read.
"""

from pathlib import Path

import pytest

from punchlist.client import setup_steps
from punchlist.config import Settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    for variable in ("PUNCHLIST_CONFIG_FILE", "PUNCHLIST_CLIENT_PATH"):
        monkeypatch.delenv(variable, raising=False)


class TestUnderTheConfigFolderOfTheUser:
    def test_the_client_file_is_in_the_folder_punchlist_under_the_variable(
        self, tmp_path: Path
    ) -> None:
        assert Settings().client_path == tmp_path / "xdg" / "punchlist" / "client.json"

    def test_the_setup_steps_end_with_that_path(self, tmp_path: Path) -> None:
        last = setup_steps(Settings().client_path)[-1]
        assert last == f"6. Save the file at {tmp_path / 'xdg' / 'punchlist' / 'client.json'}"

    def test_read_again_when_the_variable_moves(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        Settings()
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "other"))
        assert Settings().client_path == tmp_path / "other" / "punchlist" / "client.json"


class TestUnderTheHomeFolder:
    def test_when_the_variable_is_unset(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("XDG_CONFIG_HOME")
        assert Settings().client_path == tmp_path / "home" / ".config" / "punchlist" / "client.json"

    def test_when_the_variable_is_empty(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CONFIG_HOME", "")
        assert Settings().client_path == tmp_path / "home" / ".config" / "punchlist" / "client.json"

    def test_when_the_variable_is_a_relative_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CONFIG_HOME", "relative/folder")
        assert Settings().client_path == tmp_path / "home" / ".config" / "punchlist" / "client.json"

    def test_the_config_file_of_the_user_is_read_there_when_the_variable_is_relative(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CONFIG_HOME", "relative/folder")
        folder = tmp_path / "home" / ".config" / "punchlist"
        folder.mkdir(parents=True)
        (folder / "config.toml").write_text('log_level = "DEBUG"\n', encoding="utf-8")
        assert Settings().log_level == "DEBUG"


class TestWhatReplacesTheDefault:
    def test_the_variable_of_the_client_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUNCHLIST_CLIENT_PATH", str(tmp_path / "mine.json"))
        assert Settings().client_path == tmp_path / "mine.json"

    def test_the_config_file_of_the_user(self, tmp_path: Path) -> None:
        folder = tmp_path / "xdg" / "punchlist"
        folder.mkdir(parents=True)
        (folder / "config.toml").write_text(
            f'client_path = "{tmp_path / "written.json"}"\n', encoding="utf-8"
        )
        assert Settings().client_path == tmp_path / "written.json"

    def test_an_explicit_argument(self, tmp_path: Path) -> None:
        assert Settings(client_path=tmp_path / "given.json").client_path == tmp_path / "given.json"
