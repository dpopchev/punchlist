"""The token and the store are found in the folder punchlist under the state folder of the user.

Hermetic: the working folder, HOME and XDG_STATE_HOME are all under tmp_path, so no file of a
real user is read.
"""

from pathlib import Path

import pytest

from punchlist.config import Settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    for variable in ("PUNCHLIST_CONFIG_FILE", "PUNCHLIST_TOKEN_PATH", "PUNCHLIST_STORE_PATH"):
        monkeypatch.delenv(variable, raising=False)


class TestUnderTheStateFolderOfTheUser:
    def test_the_token_is_in_the_folder_punchlist_under_the_variable(self, tmp_path: Path) -> None:
        assert Settings().token_path == tmp_path / "state" / "punchlist" / "token.json"

    def test_the_store_is_in_the_folder_punchlist_under_the_variable(self, tmp_path: Path) -> None:
        assert Settings().store_path == tmp_path / "state" / "punchlist" / "store.json"

    def test_the_paths_are_absolute(self) -> None:
        assert Settings().store_path.is_absolute()

    def test_read_again_when_the_variable_moves(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        Settings()
        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "other"))
        assert Settings().token_path == tmp_path / "other" / "punchlist" / "token.json"


class TestUnderTheHomeFolder:
    def test_the_token_when_the_variable_is_unset(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("XDG_STATE_HOME")
        expected = tmp_path / "home" / ".local" / "state" / "punchlist" / "token.json"
        assert Settings().token_path == expected

    def test_the_store_when_the_variable_is_unset(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("XDG_STATE_HOME")
        expected = tmp_path / "home" / ".local" / "state" / "punchlist" / "store.json"
        assert Settings().store_path == expected

    def test_the_token_when_the_variable_is_empty(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_STATE_HOME", "")
        expected = tmp_path / "home" / ".local" / "state" / "punchlist" / "token.json"
        assert Settings().token_path == expected

    def test_the_store_when_the_variable_is_a_relative_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_STATE_HOME", "relative/folder")
        expected = tmp_path / "home" / ".local" / "state" / "punchlist" / "store.json"
        assert Settings().store_path == expected


class TestWhatReplacesTheDefault:
    def test_the_variable_of_the_token_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUNCHLIST_TOKEN_PATH", str(tmp_path / "t.json"))
        assert Settings().token_path == tmp_path / "t.json"

    def test_the_variable_of_the_store_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUNCHLIST_STORE_PATH", str(tmp_path / "s.json"))
        assert Settings().store_path == tmp_path / "s.json"

    def test_the_config_file_of_the_user_for_the_store(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
        folder = tmp_path / "xdg" / "punchlist"
        folder.mkdir(parents=True)
        (folder / "config.toml").write_text(
            f'store_path = "{tmp_path / "written.json"}"\n', encoding="utf-8"
        )
        assert Settings().store_path == tmp_path / "written.json"

    def test_an_explicit_argument_for_the_token(self, tmp_path: Path) -> None:
        assert Settings(token_path=tmp_path / "g.json").token_path == tmp_path / "g.json"
