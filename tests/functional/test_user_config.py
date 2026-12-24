"""The criterion of S-0010: a setting written in the config file of the user is used by gtasks.

Through get_settings and the parser of the command; main() is never run.
"""

from pathlib import Path

import pytest

from punchlist.cli import build_parser
from punchlist.config import get_settings

pytestmark = pytest.mark.functional


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "work").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    for variable in ("PUNCHLIST_CONFIG_FILE", "PUNCHLIST_OPEN_BROWSER"):
        monkeypatch.delenv(variable, raising=False)
    get_settings.cache_clear()


def _write_user_file(tmp_path: Path, text: str) -> None:
    (tmp_path / "xdg" / "punchlist").mkdir(parents=True)
    (tmp_path / "xdg" / "punchlist" / "config.toml").write_text(text, encoding="utf-8")


def _login_browser() -> bool:
    return build_parser(get_settings().open_browser).parse_args(["login"]).browser


def test_open_browser_written_in_the_file_makes_the_option_default_to_true(
    tmp_path: Path,
) -> None:
    _write_user_file(tmp_path, "open_browser = true\n")
    assert _login_browser() is True


def test_the_environment_beats_the_file_on_the_option(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_user_file(tmp_path, "open_browser = true\n")
    monkeypatch.setenv("PUNCHLIST_OPEN_BROWSER", "false")
    assert _login_browser() is False


def test_with_no_file_the_option_defaults_to_false() -> None:
    assert _login_browser() is False
