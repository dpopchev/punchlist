"""The run of the overview over a store that cannot be read: fakes over invented data."""

from collections.abc import Callable
from pathlib import Path

import pytest

from punchlist.overview import run
from punchlist.store import Store, StoreError, StoreFault

pytestmark = pytest.mark.command

_PATH = Path("store.json")
_NOT_TEXT_LINE = (
    "The store could not be read: its file holds bytes that are no UTF-8 text. "
    "Run punch pull to write it again."
)
_FOLDER_LINE = (
    "The store could not be read: a folder is at its path, store.json. Remove or move the folder."
)
_NOT_READABLE_LINE = (
    "The store could not be read: its file may not be read, store.json. "
    "Check the permissions of that path."
)
_CANNOT_OPEN_LINE = (
    "The store could not be read: its file cannot be opened, store.json. "
    "Check what is at that path and the folders above it."
)


def _no_save(store: Store) -> None:
    raise AssertionError("a store file that exists is never saved at the first run")


def _raising(error: StoreError) -> Callable[[], Store]:
    def load() -> Store:
        raise error

    return load


class Run:
    """One run whose load raises; it records the views shown and the lines said."""

    def __init__(self, error: StoreError) -> None:
        self.shown: list[Store] = []
        self.said: list[str] = []
        self.status = run(
            _raising(error),
            store_exists=lambda: True,
            save=_no_save,
            token_is_stored=lambda: True,
            show=lambda store, sync: self.shown.append(store),
            out=self.said.append,
        )


class TestAFileOfBytesThatAreNoText:
    @pytest.fixture
    def result(self) -> Run:
        return Run(StoreError("the file holds bytes that are no text", StoreFault.NOT_TEXT, _PATH))

    def test_the_line_says_the_bytes_are_no_text(self, result: Run) -> None:
        assert result.said == [_NOT_TEXT_LINE]

    def test_no_view_is_shown(self, result: Run) -> None:
        assert result.shown == []

    def test_the_status_is_1(self, result: Run) -> None:
        assert result.status == 1


class TestAFileThatMayNotBeRead:
    @pytest.fixture
    def result(self) -> Run:
        return Run(StoreError("the file may not be read", StoreFault.NOT_READABLE, _PATH))

    def test_the_line_names_the_path_and_says_to_check_its_permissions(self, result: Run) -> None:
        assert result.said == [_NOT_READABLE_LINE]

    def test_the_line_does_not_say_that_a_pull_writes_the_store_again(self, result: Run) -> None:
        assert "write it again" not in result.said[0]

    def test_no_view_is_shown(self, result: Run) -> None:
        assert result.shown == []

    def test_the_status_is_1(self, result: Run) -> None:
        assert result.status == 1


class TestAFolderAtTheStorePath:
    @pytest.fixture
    def result(self) -> Run:
        return Run(StoreError("a folder is at store.json", StoreFault.FOLDER, _PATH))

    def test_the_line_names_the_path_and_asks_to_remove_or_move_the_folder(
        self, result: Run
    ) -> None:
        assert result.said == [_FOLDER_LINE]

    def test_the_line_does_not_say_that_a_pull_writes_the_store_again(self, result: Run) -> None:
        assert "write it again" not in result.said[0]

    def test_no_view_is_shown(self, result: Run) -> None:
        assert result.shown == []

    def test_the_status_is_1(self, result: Run) -> None:
        assert result.status == 1


class TestAReadThatCannotOpen:
    @pytest.fixture
    def result(self) -> Run:
        return Run(StoreError("the file cannot be opened", StoreFault.CANNOT_OPEN, _PATH))

    def test_the_line_names_the_path_and_says_what_is_at_it(self, result: Run) -> None:
        assert result.said == [_CANNOT_OPEN_LINE]

    def test_no_view_is_shown(self, result: Run) -> None:
        assert result.shown == []

    def test_the_status_is_1(self, result: Run) -> None:
        assert result.status == 1
