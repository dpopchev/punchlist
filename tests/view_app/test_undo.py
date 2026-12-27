"""The shell of the view over u: it takes back the last change of the run, one per press."""

import asyncio
import re
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import TitleRow, ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), (_task("a", "10"), _task("b", "20"))),
        StoredList(TaskList("l2", "Empty", ""), ()),
    )
)
_SYNC_LINE = "Local only: no sync is set up."
_UNSAVED_LINE = "The change could not be saved: disk full. The store is as it was."
_TO_A = ["l"]


@dataclass(frozen=True)
class _Seen:
    """The screen after the keys: the tasks, the line, the row at the bottom, the saves."""

    tasks: str
    line: str
    row_value: str
    focus: str
    saved: tuple[Store, ...]


def _seen(keys: Sequence[str], *, fails_from: int | None = None) -> _Seen:
    """Run the app with a fake save, press the keys, and read the screen.

    With `fails_from` every save from that call on fails, as a disk that is full does.
    """
    saved: list[Store] = []
    calls: list[int] = []

    def save(stored: Store) -> None:
        calls.append(1)
        if fails_from is not None and len(calls) >= fails_from:
            raise OSError("disk full")
        saved.append(stored)

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, save, lambda: "n")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
            await pilot.pause()
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#sync", Static).render()),
                app.query_one(TitleRow).value,
                focused[0],
                tuple(saved),
            )

    return asyncio.run(drive())


def _marked(seen: _Seen) -> str:
    """The title of the task of the row marked in the tasks."""
    rows = [row for row in seen.tasks.splitlines() if row.startswith(">")]
    return re.sub(r"^>\s*\[.\] ", "", rows[0]) if rows else ""


class TestU:
    def test_it_takes_back_a_mark_in_the_row(self) -> None:
        assert _seen([*_TO_A, "x", "u"]).tasks == "> [ ] a\n  [ ] b"

    def test_it_saves_the_store_as_it_was(self) -> None:
        assert _seen([*_TO_A, "x", "u"]).saved[-1] == _STORE

    def test_it_takes_back_one_change_per_press(self) -> None:
        saved = _seen([*_TO_A, "x", "j", "x", "u"]).saved[-1]
        assert saved.lists[0].tasks[1].status is TaskStatus.NEEDS_ACTION

    def test_the_second_press_takes_back_the_change_before(self) -> None:
        assert _seen([*_TO_A, "x", "j", "x", "u", "u"]).saved[-1] == _STORE

    def test_it_selects_the_row_the_view_had_before_the_change(self) -> None:
        assert _marked(_seen([*_TO_A, "j", "x", "k", "u"])) == "b"

    def test_it_brings_back_the_focus_the_view_had_before_the_change(self) -> None:
        assert _seen([*_TO_A, "x", "h", "u"]).focus == "tasks"

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _seen([*_TO_A, "x", "u"]).line == _SYNC_LINE


class TestNothingToUndo:
    def test_u_saves_nothing(self) -> None:
        assert _seen([*_TO_A, "u"]).saved == ()

    def test_u_leaves_the_tasks(self) -> None:
        assert _seen([*_TO_A, "u"]).tasks == "> [ ] a\n  [ ] b"

    def test_a_u_more_than_the_changes_saves_nothing_more(self) -> None:
        assert len(_seen([*_TO_A, "x", "u", "u"]).saved) == 2


class TestWhileTheTitleIsTyped:
    def test_u_types_its_letter(self) -> None:
        assert _seen([*_TO_A, "x", "o", "u"]).row_value == "u"

    def test_u_undoes_nothing_while_the_row_is_open(self) -> None:
        assert len(_seen([*_TO_A, "x", "o", "u"]).saved) == 1


class TestAPendingD:
    def test_u_after_a_single_d_is_used_up_and_undoes_nothing(self) -> None:
        assert len(_seen([*_TO_A, "x", "d", "u"]).saved) == 1

    def test_the_next_u_undoes(self) -> None:
        assert _seen([*_TO_A, "x", "d", "u", "u"]).saved[-1] == _STORE


class TestASaveThatFails:
    def test_the_line_says_the_change_could_not_be_saved(self) -> None:
        assert _seen([*_TO_A, "x", "u"], fails_from=2).line == _UNSAVED_LINE

    def test_the_change_stays(self) -> None:
        assert _seen([*_TO_A, "x", "u"], fails_from=2).tasks == "> [ ] b\n  [x] a"

    def test_the_next_press_tries_the_same_change_again(self) -> None:
        assert len(_seen([*_TO_A, "x", "u", "u"], fails_from=2).saved) == 1
