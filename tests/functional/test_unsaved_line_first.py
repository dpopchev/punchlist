"""The criterion of S-0059: the line of a save that failed says first that the store is as it was.

Through ViewApp with the test driver of Textual, with the real save of the store over a file in a
temporary folder. A folder lies at the name of the staged file, so the save fails, and the keys l
and x are pressed; never main(). The data is invented.
"""

import asyncio
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList, save_store, write_store_text
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import ELLIPSIS
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_NOT_YET = pytest.mark.xfail(
    strict=True, reason="S-0059: the line of a failed save ends with those words"
)
_FIRST_WORDS = "Change not saved, the store is as it was: "
_CAUSE = "[Errno 21] Is a directory: "
_ROW_CELLS = 78
_WIDE = 400


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store((StoredList(TaskList("l1", "Errands", ""), (_task("a", "1"), _task("b", "2"))),))


@dataclass(frozen=True)
class _Seen:
    """The line under the columns after x, the staged path and the store file before and after."""

    line: str
    staged: Path
    before: bytes
    after: bytes


def _scenario(folder: Path, width: int) -> _Seen:
    """Mark a task done in a terminal `width` columns wide, with a folder at the staged name."""
    path = folder / "store.json"
    save = partial(save_store, path, write_text=write_store_text)
    save(_STORE)
    before = path.read_bytes()
    staged = folder / "store.json.tmp"
    staged.mkdir()

    async def drive() -> str:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, save, lambda: "new")
        async with app.run_test(size=(width, 24)) as pilot:
            await pilot.pause()
            await pilot.press("l", "x")
            await pilot.pause()
            return str(app.query_one("#sync", Static).render())

    line = asyncio.run(drive())
    return _Seen(line, staged, before, path.read_bytes())


@_NOT_YET
class TestTheLineSaysFirstWhatHappenedToTheStore:
    def test_at_80_columns_it_starts_with_both_facts(self, tmp_path: Path) -> None:
        assert _scenario(tmp_path, 80).line.startswith(_FIRST_WORDS)

    def test_the_cause_of_the_system_follows_them(self, tmp_path: Path) -> None:
        assert _scenario(tmp_path, 80).line.startswith(_FIRST_WORDS + _CAUSE)

    def test_on_a_row_wide_enough_the_cause_ends_the_line(self, tmp_path: Path) -> None:
        seen = _scenario(tmp_path, _WIDE)

        assert seen.line == f"{_FIRST_WORDS}{_CAUSE}'{seen.staged}'."


class TestTheLineOfASaveThatFailedAt80Columns:
    def test_it_holds_at_most_78_cells(self, tmp_path: Path) -> None:
        assert len(_scenario(tmp_path, 80).line) <= _ROW_CELLS

    def test_it_ends_with_the_mark_of_a_cut(self, tmp_path: Path) -> None:
        assert _scenario(tmp_path, 80).line.endswith(ELLIPSIS)

    def test_the_store_file_is_as_it_was(self, tmp_path: Path) -> None:
        seen = _scenario(tmp_path, 80)

        assert seen.after == seen.before
