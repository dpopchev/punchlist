"""The file of the reading a pull that met a conflict keeps beside the store."""

from pathlib import Path

import pytest

from punchlist.reading import load_reading, reading_path, remove_reading_file, save_reading
from punchlist.store import Store, StoredList, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge

_ALPHA = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
_READ = Store((StoredList(TaskList("l1", "Errands", ""), (_ALPHA,)),))


def _save(path: Path, read: Store | None) -> None:
    """Save the reading at the path with the real effects."""
    save_reading(path, read, write_text=write_store_text, remove_file=remove_reading_file)


def test_it_stands_beside_the_store_and_is_named_after_it() -> None:
    assert reading_path(Path("data/mine.json")) == Path("data/mine.google.json")


def test_a_reading_saved_is_loaded_as_it_was(tmp_path: Path) -> None:
    _save(tmp_path / "r.json", _READ)
    assert load_reading(tmp_path / "r.json", read_text=read_text_file) == _READ


def test_a_reading_of_an_account_with_no_task_list_is_a_reading(tmp_path: Path) -> None:
    _save(tmp_path / "r.json", Store())
    assert load_reading(tmp_path / "r.json", read_text=read_text_file) == Store()


def test_only_the_user_can_read_it(tmp_path: Path) -> None:
    _save(tmp_path / "r.json", _READ)
    assert (tmp_path / "r.json").stat().st_mode & 0o777 == 0o600


def test_none_removes_the_one_kept_before(tmp_path: Path) -> None:
    _save(tmp_path / "r.json", _READ)
    _save(tmp_path / "r.json", None)
    assert list(tmp_path.iterdir()) == []


def test_none_where_none_is_kept_is_no_error(tmp_path: Path) -> None:
    _save(tmp_path / "r.json", None)
    assert list(tmp_path.iterdir()) == []


def test_with_no_file_there_is_no_reading(tmp_path: Path) -> None:
    assert load_reading(tmp_path / "r.json", read_text=read_text_file) is None


def test_a_folder_at_its_path_reads_as_none(tmp_path: Path) -> None:
    assert load_reading(tmp_path, read_text=read_text_file) is None


@pytest.mark.parametrize("held", [b"no store", b"\xff\xfe"])
def test_a_file_that_holds_no_store_reads_as_none(tmp_path: Path, held: bytes) -> None:
    (tmp_path / "r.json").write_bytes(held)
    assert load_reading(tmp_path / "r.json", read_text=read_text_file) is None
