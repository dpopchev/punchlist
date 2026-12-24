"""Tests for the load, the save and the file write of the store, on tmp_path."""

import errno
from pathlib import Path

import pytest

from punchlist.store import (
    Store,
    StoredList,
    StoreError,
    StoreFault,
    load_store,
    save_store,
    store_to_text,
    write_store_text,
)
from punchlist.task_list import TaskList
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge

_STORE = Store((StoredList(TaskList("l1", "Home", "u1"), ()),))
_OTHER = Store((StoredList(TaskList("l2", "Work", "u2"), ()),))


def _missing(path: Path) -> str:
    raise FileNotFoundError(path)


def _denied(path: Path) -> str:
    raise PermissionError(errno.EACCES, "Permission denied", str(path))


def _looping(path: Path) -> str:
    raise OSError(errno.ELOOP, "Too many levels of symbolic links", str(path))


def test_the_load_of_a_missing_file_is_the_empty_store() -> None:
    assert load_store(Path("store.json"), read_text=_missing) == Store()


def test_the_load_of_a_valid_file_is_its_store() -> None:
    assert load_store(Path("store.json"), read_text=lambda path: store_to_text(_STORE)) == _STORE


def test_the_load_of_a_file_that_holds_no_store_is_refused() -> None:
    with pytest.raises(StoreError):
        load_store(Path("store.json"), read_text=lambda path: "not a store")


def test_a_file_that_holds_no_store_has_the_cause_not_a_store() -> None:
    with pytest.raises(StoreError) as refused:
        load_store(Path("store.json"), read_text=lambda path: "not a store")
    assert refused.value.cause is StoreFault.NOT_A_STORE


def test_a_folder_at_the_path_is_refused_as_a_folder(tmp_path: Path) -> None:
    (tmp_path / "store.json").mkdir()
    with pytest.raises(StoreError) as refused:
        load_store(tmp_path / "store.json", read_text=read_text_file)
    assert refused.value.cause is StoreFault.FOLDER


def test_bytes_that_are_no_text_are_refused_as_not_text(tmp_path: Path) -> None:
    (tmp_path / "store.json").write_bytes(b"\xff")
    with pytest.raises(StoreError) as refused:
        load_store(tmp_path / "store.json", read_text=read_text_file)
    assert refused.value.cause is StoreFault.NOT_TEXT


def test_the_writer_replaces_a_file_of_bytes_that_are_no_text(tmp_path: Path) -> None:
    (tmp_path / "store.json").write_bytes(b"\xff")
    write_store_text(tmp_path / "store.json", store_to_text(_STORE))
    assert read_text_file(tmp_path / "store.json") == store_to_text(_STORE)


def test_the_save_puts_the_text_of_the_store_at_the_path() -> None:
    written: list[tuple[Path, str]] = []
    save_store(
        Path("store.json"), _STORE, write_text=lambda path, text: written.append((path, text))
    )
    assert written == [(Path("store.json"), store_to_text(_STORE))]


def test_the_reader_reads_the_text_of_the_file(tmp_path: Path) -> None:
    (tmp_path / "store.json").write_text("text", encoding="utf-8")
    assert read_text_file(tmp_path / "store.json") == "text"


def test_the_writer_puts_the_text_at_the_path(tmp_path: Path) -> None:
    write_store_text(tmp_path / "store.json", store_to_text(_STORE))
    assert (tmp_path / "store.json").read_text(encoding="utf-8") == store_to_text(_STORE)


def test_the_writer_makes_the_folder(tmp_path: Path) -> None:
    write_store_text(tmp_path / "state" / "store.json", store_to_text(_STORE))
    assert (tmp_path / "state" / "store.json").is_file()


def test_the_file_is_private_to_its_owner(tmp_path: Path) -> None:
    write_store_text(tmp_path / "store.json", store_to_text(_STORE))
    assert (tmp_path / "store.json").stat().st_mode & 0o777 == 0o600


def test_a_second_write_replaces_the_first(tmp_path: Path) -> None:
    write_store_text(tmp_path / "store.json", store_to_text(_STORE))
    write_store_text(tmp_path / "store.json", store_to_text(_OTHER))
    assert (tmp_path / "store.json").read_text(encoding="utf-8") == store_to_text(_OTHER)


def test_no_staged_file_is_left_after_a_write(tmp_path: Path) -> None:
    write_store_text(tmp_path / "store.json", store_to_text(_STORE))
    assert sorted(path.name for path in tmp_path.iterdir()) == ["store.json"]


class TestAFileThatMayNotBeRead:
    def test_the_load_is_refused(self) -> None:
        with pytest.raises(StoreError):
            load_store(Path("store.json"), read_text=_denied)

    def test_the_cause_is_not_readable(self) -> None:
        with pytest.raises(StoreError) as refused:
            load_store(Path("store.json"), read_text=_denied)
        assert refused.value.cause is StoreFault.NOT_READABLE

    def test_the_path_is_named(self) -> None:
        with pytest.raises(StoreError) as refused:
            load_store(Path("store.json"), read_text=_denied)
        assert refused.value.path == Path("store.json")


class TestAReadThatCannotOpen:
    def test_the_load_is_refused(self) -> None:
        with pytest.raises(StoreError):
            load_store(Path("store.json"), read_text=_looping)

    def test_the_cause_is_cannot_open(self) -> None:
        with pytest.raises(StoreError) as refused:
            load_store(Path("store.json"), read_text=_looping)
        assert refused.value.cause is StoreFault.CANNOT_OPEN

    def test_the_path_is_named(self) -> None:
        with pytest.raises(StoreError) as refused:
            load_store(Path("store.json"), read_text=_looping)
        assert refused.value.path == Path("store.json")


class TestARefusedText:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        path = tmp_path / "store.json"
        path.write_text(store_to_text(_STORE), encoding="utf-8")
        with pytest.raises(StoreError):
            write_store_text(path, "not a store")
        return path

    def test_the_old_file_is_as_it_was(self, path: Path) -> None:
        assert path.read_text(encoding="utf-8") == store_to_text(_STORE)

    def test_no_staged_file_is_left(self, path: Path) -> None:
        assert sorted(entry.name for entry in path.parent.iterdir()) == ["store.json"]
