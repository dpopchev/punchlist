"""The files of the user are in the folders punchlist; a folder gtasks is neither read nor named.

Hermetic: the working folder, HOME, XDG_CONFIG_HOME, XDG_STATE_HOME and XDG_DATA_HOME are all under
tmp_path.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from punchlist.config import Settings, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdgstate"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdgdata"))
    for name in ("CONFIG_FILE", "LOG_LEVEL", "CLIENT_PATH", "TOKEN_PATH", "STORE_PATH"):
        monkeypatch.delenv(f"PUNCHLIST_{name}", raising=False)
    get_settings.cache_clear()


def _write_config(tmp_path: Path, folder: str) -> None:
    """Write a config.toml with log_level DEBUG in the folder under the config folder."""
    (tmp_path / "xdg" / folder).mkdir(parents=True)
    path = tmp_path / "xdg" / folder / "config.toml"
    path.write_text('log_level = "DEBUG"\n', encoding="utf-8")


def test_the_config_file_of_the_folder_punchlist_is_read(tmp_path: Path) -> None:
    _write_config(tmp_path, "punchlist")
    assert Settings().log_level == "DEBUG"


def test_the_config_file_of_the_folder_gtasks_is_not_read(tmp_path: Path) -> None:
    _write_config(tmp_path, "gtasks")
    assert Settings().log_level == "INFO"


@pytest.mark.parametrize(
    ("path", "folder"),
    [
        (lambda settings: settings.client_path, "xdg"),
        (lambda settings: settings.token_path, "xdgstate"),
        (lambda settings: settings.store_path, "xdgdata"),
    ],
    ids=["client", "token", "store"],
)
def test_a_file_of_the_user_is_in_the_folder_punchlist(
    tmp_path: Path, path: Callable[[Settings], Path], folder: str
) -> None:
    assert path(Settings()).parent == tmp_path / folder / "punchlist"
