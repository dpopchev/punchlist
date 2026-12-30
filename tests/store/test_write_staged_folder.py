"""Tests of a write of a store when a folder stands at the name of its staged file.

The error of the staging is the one a failed save raises; a removal of the staged file that fails
too does not replace it, and the file at the path is left as it was.
"""

from pathlib import Path

import pytest

from punchlist.reading import remove_reading_file, save_reading
from punchlist.store import Store, StoredList, save_store, store_to_text, write_store_text
from punchlist.task_list import TaskList
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge

_STORE = Store((StoredList(TaskList("l1", "Home", "u1"), ()),))
_OLD = Store((StoredList(TaskList("l2", "Work", "u2"), ()),))


class TestAFolderAtTheStagedName:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        (tmp_path / "store.json.tmp").mkdir()
        (tmp_path / "store.json").write_text(store_to_text(_OLD), encoding="utf-8")
        with pytest.raises(IsADirectoryError):
            write_store_text(tmp_path / "store.json", store_to_text(_STORE))
        return tmp_path / "store.json"

    def test_the_file_at_the_path_is_as_it_was(self, path: Path) -> None:
        assert read_text_file(path) == store_to_text(_OLD)

    def test_the_error_names_the_staged_file(self, tmp_path: Path) -> None:
        (tmp_path / "store.json.tmp").mkdir()
        with pytest.raises(IsADirectoryError) as raised:
            write_store_text(tmp_path / "store.json", store_to_text(_STORE))
        assert raised.value.filename == str(tmp_path / "store.json.tmp")

    @pytest.mark.xfail(
        strict=True,
        reason="the removal of the staged file raises while the write's error is handled",
    )
    def test_the_writer_raises_its_error_with_no_other_handled(self, tmp_path: Path) -> None:
        (tmp_path / "store.json.tmp").mkdir()
        with pytest.raises(IsADirectoryError) as raised:
            write_store_text(tmp_path / "store.json", store_to_text(_STORE))
        assert raised.value.__context__ is None

    @pytest.mark.xfail(
        strict=True, reason="the save of the store passes on the removal's error the same way"
    )
    def test_a_save_of_the_store_raises_its_error_with_no_other_handled(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "store.json.tmp").mkdir()
        with pytest.raises(IsADirectoryError) as raised:
            save_store(tmp_path / "store.json", _STORE, write_text=write_store_text)
        assert raised.value.__context__ is None

    @pytest.mark.xfail(
        strict=True, reason="the kept reading passes on the removal's error the same way"
    )
    def test_a_kept_reading_raises_its_error_with_no_other_handled(self, tmp_path: Path) -> None:
        (tmp_path / "store.google.json.tmp").mkdir()
        with pytest.raises(IsADirectoryError) as raised:
            save_reading(
                tmp_path / "store.google.json",
                _STORE,
                write_text=write_store_text,
                remove_file=remove_reading_file,
            )
        assert raised.value.__context__ is None
