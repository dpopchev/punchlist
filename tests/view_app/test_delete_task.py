"""The shell of the view over dd: d arms, a second d deletes, any other key is used up."""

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


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (_task("a", "10"), _task("a1", "10", "a"), _task("b", "20"), _task("c", "30")),
        ),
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
    row_shown: bool
    row_value: str
    focus: str
    saved: tuple[Store, ...]


def _seen(keys: Sequence[str], store: Store = _STORE, *, full: bool = False) -> _Seen:
    """Run the app with a fake save, press the keys, and read the screen.

    With `full` every save fails, as a disk that is full does.
    """
    saved: list[Store] = []

    def save(stored: Store) -> None:
        if full:
            raise OSError("disk full")
        saved.append(stored)

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, save, lambda: "n")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
            await pilot.pause()
            row = app.query_one(TitleRow)
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#sync", Static).render()),
                row.display,
                row.value,
                focused[0],
                tuple(saved),
            )

    return asyncio.run(drive())


def _marked(seen: _Seen) -> str:
    """The title of the task of the row marked in the tasks."""
    rows = [row for row in seen.tasks.splitlines() if row.startswith(">")]
    return re.sub(r"^>\s*\[.\] ", "", rows[0]) if rows else ""


class TestDD:
    def test_the_task_goes_with_its_subtask_and_the_next_takes_its_row(self) -> None:
        assert _seen([*_TO_A, "d", "d"]).tasks == "> [ ] b\n  [ ] c"

    def test_the_store_is_saved_once(self) -> None:
        assert len(_seen([*_TO_A, "d", "d"]).saved) == 1

    def test_the_saved_store_holds_the_other_tasks_alone(self) -> None:
        saved = _seen([*_TO_A, "d", "d"]).saved[-1]
        assert [task.id for task in saved.lists[0].tasks] == ["b", "c"]

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _seen([*_TO_A, "d", "d"]).line == _SYNC_LINE

    def test_the_last_task_gone_the_selection_goes_to_the_last_one(self) -> None:
        assert _marked(_seen([*_TO_A, "j", "j", "j", "d", "d"])) == "b"

    def test_a_third_d_arms_again_and_deletes_nothing(self) -> None:
        assert len(_seen([*_TO_A, "d", "d", "d"]).saved) == 1

    def test_a_fourth_d_deletes_the_next(self) -> None:
        assert len(_seen([*_TO_A, "d", "d", "d", "d"]).saved) == 2


class TestAnotherKeyAfterD:
    def test_it_deletes_nothing(self) -> None:
        assert _seen([*_TO_A, "d", "j"]).saved == ()

    def test_j_is_used_up_and_moves_nothing(self) -> None:
        assert _marked(_seen([*_TO_A, "d", "j"])) == "a"

    def test_l_is_used_up_and_moves_no_focus(self) -> None:
        assert _seen([*_TO_A, "d", "l"]).focus == "tasks"

    def test_h_is_used_up_and_moves_no_focus(self) -> None:
        assert _seen([*_TO_A, "d", "h"]).focus == "tasks"

    def test_x_is_used_up_and_marks_nothing_done(self) -> None:
        assert _seen([*_TO_A, "d", "x"]).saved == ()

    def test_o_is_used_up_and_opens_no_row(self) -> None:
        assert not _seen([*_TO_A, "d", "o"]).row_shown

    def test_escape_is_used_up_and_the_next_d_arms_afresh(self) -> None:
        assert _seen([*_TO_A, "d", "escape", "d"]).saved == ()

    def test_the_second_key_after_it_acts_as_always(self) -> None:
        assert _marked(_seen([*_TO_A, "d", "j", "j"])) == "a1"

    def test_a_d_after_it_arms_and_the_next_d_deletes(self) -> None:
        assert len(_seen([*_TO_A, "d", "j", "d", "d"]).saved) == 1


class TestNothingToDelete:
    def test_with_the_focus_on_the_task_lists_nothing_is_saved(self) -> None:
        assert _seen(["d", "d"]).saved == ()

    def test_with_the_focus_on_the_detail_nothing_is_saved(self) -> None:
        assert _seen([*_TO_A, "l", "d", "d"]).saved == ()

    def test_on_a_task_list_with_no_task_nothing_is_saved(self) -> None:
        assert _seen(["j", "l", "d", "d"]).saved == ()

    def test_a_d_where_nothing_is_deleted_arms_nothing_so_the_next_key_acts(self) -> None:
        assert _seen(["l", "l", "d", "h"]).focus == "tasks"


class TestWhileTheTitleIsTyped:
    def test_d_types_its_letter(self) -> None:
        assert _seen([*_TO_A, "o", "d", "d"]).row_value == "dd"

    def test_a_d_typed_arms_nothing_after_the_row_closes(self) -> None:
        assert _seen([*_TO_A, "o", "d", "escape", "d"]).saved == ()

    def test_a_d_typed_in_the_row_of_an_edit_deletes_nothing(self) -> None:
        assert _seen([*_TO_A, "i", "d", "d"]).saved == ()


class TestASaveThatFails:
    def test_the_line_says_the_change_could_not_be_saved(self) -> None:
        assert _seen([*_TO_A, "d", "d"], full=True).line == _UNSAVED_LINE

    def test_the_tasks_are_as_they_were(self) -> None:
        assert _seen([*_TO_A, "d", "d"], full=True).tasks.splitlines()[0] == "> [ ] a"

    def test_the_task_is_still_selected_and_the_next_key_is_not_used_up(self) -> None:
        assert _marked(_seen([*_TO_A, "d", "d", "j"], full=True)) == "a1"
