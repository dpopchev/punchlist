"""Whether a store file is at its path: whatever is there counts -- edge tests on tmp_path."""

import os
from pathlib import Path

import pytest

from punchlist.store import Store, store_file_exists, store_to_text

pytestmark = pytest.mark.edge


def test_a_file_that_holds_a_store_is_a_store_file(tmp_path: Path) -> None:
    path = tmp_path / "store.json"
    path.write_text(store_to_text(Store()), encoding="utf-8")
    assert store_file_exists(path)


def test_an_empty_file_is_a_store_file(tmp_path: Path) -> None:
    path = tmp_path / "store.json"
    path.write_text("", encoding="utf-8")
    assert store_file_exists(path)


def test_a_file_that_holds_no_store_is_a_store_file_all_the_same(tmp_path: Path) -> None:
    path = tmp_path / "store.json"
    path.write_text("this text is not a store", encoding="utf-8")
    assert store_file_exists(path)


def test_a_folder_at_the_path_is_a_store_file_for_the_load_to_refuse(tmp_path: Path) -> None:
    (tmp_path / "store.json").mkdir()
    assert store_file_exists(tmp_path / "store.json")


def test_a_broken_link_at_the_path_is_a_store_file_for_the_load_to_read(tmp_path: Path) -> None:
    (tmp_path / "store.json").symlink_to(tmp_path / "nowhere.json")
    assert store_file_exists(tmp_path / "store.json")


def test_a_file_above_the_path_is_a_store_file_for_the_load_to_refuse(tmp_path: Path) -> None:
    (tmp_path / "data").write_text("invented", encoding="utf-8")
    assert store_file_exists(tmp_path / "data" / "store.json")


@pytest.mark.skipif(os.geteuid() == 0, reason="root may search any folder")
def test_a_folder_above_the_path_that_may_not_be_searched_is_a_store_file_for_the_load_to_refuse(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "closed"
    folder.mkdir()
    folder.chmod(0o000)
    try:
        assert store_file_exists(folder / "store.json")
    finally:
        folder.chmod(0o700)


def test_nothing_at_the_path_is_no_store_file(tmp_path: Path) -> None:
    assert not store_file_exists(tmp_path / "store.json")


def test_no_folder_above_the_path_is_no_store_file(tmp_path: Path) -> None:
    assert not store_file_exists(tmp_path / "data" / "store.json")
