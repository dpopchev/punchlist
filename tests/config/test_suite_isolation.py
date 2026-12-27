"""The root conftest keeps the config, state and home folders of a real user out of every test."""

import os
from pathlib import Path

import pytest

from punchlist.config import get_settings

pytestmark = pytest.mark.edge  # the fixture moves the environment the settings read


def test_config_folder_of_the_user_is_under_the_base_temp_folder(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    folder = Path(os.environ["XDG_CONFIG_HOME"])
    assert folder.is_relative_to(tmp_path_factory.getbasetemp())


def test_config_folder_of_the_user_holds_no_file() -> None:
    assert list(Path(os.environ["XDG_CONFIG_HOME"]).iterdir()) == []


def test_state_folder_of_the_user_is_under_the_base_temp_folder(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    folder = Path(os.environ["XDG_STATE_HOME"])
    assert folder.is_relative_to(tmp_path_factory.getbasetemp())


def test_state_folder_of_the_user_holds_no_file() -> None:
    assert list(Path(os.environ["XDG_STATE_HOME"]).iterdir()) == []


def test_data_folder_of_the_user_is_under_the_base_temp_folder(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    folder = Path(os.environ["XDG_DATA_HOME"])
    assert folder.is_relative_to(tmp_path_factory.getbasetemp())


def test_data_folder_of_the_user_holds_no_file() -> None:
    folder = Path(os.environ["XDG_DATA_HOME"])
    assert (folder.is_dir(), list(folder.iterdir()) if folder.is_dir() else None) == (True, [])


def test_home_folder_of_the_user_is_under_the_base_temp_folder(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    folder = Path(os.environ["HOME"])
    assert folder.is_relative_to(tmp_path_factory.getbasetemp())


def test_home_folder_of_the_user_holds_no_file() -> None:
    assert list(Path(os.environ["HOME"]).iterdir()) == []


def test_settings_cache_is_full_after_a_get() -> None:
    get_settings()
    assert get_settings.cache_info().currsize == 1


def test_settings_cache_is_empty_in_the_test_after_a_get() -> None:
    assert get_settings.cache_info().currsize == 0


def test_no_editor_of_the_shell_is_set_in_a_test() -> None:
    assert os.environ.get("EDITOR") is None


def test_no_visual_editor_of_the_shell_is_set_in_a_test() -> None:
    assert os.environ.get("VISUAL") is None
