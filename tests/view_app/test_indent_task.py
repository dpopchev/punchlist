"""The shell of the view over > and <: a task a subtask or top-level again, off with a row open."""

import asyncio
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


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (_task("a", "10"), _task("b", "20"), _task("b1", "10", "b"), _task("c", "30")),
        ),
        StoredList(TaskList("l2", "Empty", ""), ()),
    )
)
_UNSAVED_LINE = "The change could not be saved: disk full. The store is as it was."
_IN = "greater_than_sign"
_OUT = "less_than_sign"
_TO_C = ["l", "j", "j", "j"]
_TO_B1 = ["l", "j", "j"]


@dataclass(frozen=True)
class _Seen:
    """The screen after the keys: the tasks, the line, the row at the bottom, the saves."""

    tasks: str
    line: str
    row_value: str
    saved: tuple[Store, ...]


def _seen(keys: Sequence[str], *, full: bool = False) -> _Seen:
    """Run the app with a fake save, press the keys, and read the screen.

    With `full` every save fails, as a disk that is full does.
    """
    saved: list[Store] = []

    def save(stored: Store) -> None:
        if full:
            raise OSError("disk full")
        saved.append(stored)

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, save, lambda: "n")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return _Seen(
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#sync", Static).render()),
                app.query_one(TitleRow).value,
                tuple(saved),
            )

    return asyncio.run(drive())


class TestGreaterThan:
    def test_the_task_is_drawn_a_subtask_and_selected(self) -> None:
        tasks = _seen([*_TO_C, _IN]).tasks
        assert tasks == "  [ ] a\n  [ ] b\n    [ ] b1\n>   [ ] c"

    def test_the_change_is_saved_once(self) -> None:
        assert len(_seen([*_TO_C, _IN]).saved) == 1

    def test_the_character_works_as_the_key_does(self) -> None:
        assert _seen([*_TO_C, ">"]).tasks == _seen([*_TO_C, _IN]).tasks


class TestLessThan:
    def test_the_subtask_is_drawn_top_level_below_its_parent_and_selected(self) -> None:
        tasks = _seen([*_TO_B1, _OUT]).tasks
        assert tasks == "  [ ] a\n  [ ] b\n> [ ] b1\n  [ ] c"

    def test_the_change_is_saved_once(self) -> None:
        assert len(_seen([*_TO_B1, _OUT]).saved) == 1


class TestNothingToChange:
    def test_greater_than_on_a_subtask_saves_nothing(self) -> None:
        assert _seen([*_TO_B1, _IN]).saved == ()

    def test_less_than_on_a_top_level_task_saves_nothing(self) -> None:
        assert _seen([*_TO_C, _OUT]).saved == ()


class TestU:
    def test_u_takes_back_greater_than(self) -> None:
        assert _seen([*_TO_C, _IN, "u"]).saved[-1] == _STORE

    def test_u_takes_back_less_than(self) -> None:
        assert _seen([*_TO_B1, _OUT, "u"]).saved[-1] == _STORE

    def test_u_after_greater_than_draws_the_task_top_level_again_and_selected(self) -> None:
        assert _seen([*_TO_C, _IN, "u"]).tasks == "  [ ] a\n  [ ] b\n    [ ] b1\n> [ ] c"

    def test_u_after_a_key_that_changed_nothing_saves_nothing(self) -> None:
        assert _seen([*_TO_C, _OUT, "u"]).saved == ()


class TestWhileTheTitleIsTyped:
    def test_greater_than_types_its_character_in_the_row_of_a_new_task(self) -> None:
        assert _seen([*_TO_C, "o", _IN]).row_value == ">"

    def test_less_than_types_its_character_in_the_row_of_an_edit(self) -> None:
        assert _seen([*_TO_B1, "i", _OUT]).row_value == "b1<"

    def test_greater_than_changes_nothing_while_the_row_is_open(self) -> None:
        assert _seen([*_TO_C, "o", _IN]).saved == ()

    def test_less_than_changes_nothing_while_the_row_is_open(self) -> None:
        assert _seen([*_TO_B1, "o", _OUT]).saved == ()

    def test_greater_than_acts_again_once_the_row_is_closed(self) -> None:
        assert len(_seen([*_TO_C, "o", "escape", _IN]).saved) == 1


class TestAPendingD:
    def test_greater_than_is_used_up_and_changes_nothing(self) -> None:
        assert _seen([*_TO_C, "d", _IN]).saved == ()

    def test_less_than_is_used_up_and_changes_nothing(self) -> None:
        assert _seen([*_TO_B1, "d", _OUT]).saved == ()

    def test_the_next_key_acts_as_always(self) -> None:
        assert len(_seen([*_TO_C, "d", _IN, _IN]).saved) == 1

    def test_the_next_d_arms_afresh_and_deletes_nothing(self) -> None:
        assert _seen([*_TO_C, "d", _IN, "d"]).saved == ()


class TestASaveThatFails:
    def test_the_line_says_the_change_could_not_be_saved(self) -> None:
        assert _seen([*_TO_C, _IN], full=True).line == _UNSAVED_LINE

    def test_the_task_stays_where_it_was(self) -> None:
        tasks = _seen([*_TO_C, _IN], full=True).tasks
        assert tasks == "  [ ] a\n  [ ] b\n    [ ] b1\n> [ ] c"
