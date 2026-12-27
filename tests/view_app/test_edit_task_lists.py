"""The shell of the view over o, O and dd on the task lists: the row, the question, the answer."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList, local_change_count, pulled_store
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import TitleRow, ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Trips", ""), (_task("a", "10"), _task("b", "20"))),
            StoredList(TaskList("l2", "Empty", ""), ()),
        )
    ),
)
_UNSAVED_LINE = "The change could not be saved: disk full. The store is as it was."
_ASK = "Delete this task list with its 2 tasks? y deletes, any other key keeps"
_TO_EMPTY = ["j"]
_DD = ["d", "d"]


@dataclass(frozen=True)
class _Seen:
    """The screen after the keys: the task lists, the tasks, the line, the row at the bottom, the
    question, the focus and the saves."""

    lists: str
    tasks: str
    line: str
    row_shown: bool
    row_value: str
    hint: str
    ask: str
    ask_shown: bool
    focus: str
    saved: tuple[Store, ...]


def _seen(keys: Sequence[str], store: Store = _STORE, *, full: bool = False) -> _Seen:
    """Run the app with a fake save, press the keys one by one, and read the screen.

    With `full` every save fails, as a disk that is full does.
    """
    saved: list[Store] = []

    def save(stored: Store) -> None:
        if full:
            raise OSError("disk full")
        saved.append(stored)

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, save, lambda: "n1")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
            await pilot.pause()
            row = app.query_one(TitleRow)
            ask = app.query_one("#ask", Static)
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                str(app.query_one("#lists", Static).render()),
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#sync", Static).render()),
                row.display,
                row.value,
                row.placeholder,
                str(ask.render()),
                ask.display,
                focused[0],
                tuple(saved),
            )

    return asyncio.run(drive())


class TestOAndUpperOOnTheTaskLists:
    def test_o_opens_the_row_for_the_title_of_a_task_list(self) -> None:
        assert _seen(["o"]).hint == "Title of the new task list: Enter saves, Esc cancels"

    def test_o_with_the_focus_on_the_tasks_opens_the_row_for_a_task(self) -> None:
        assert _seen(["l", "o"]).hint == "Title of the new task: Enter saves, Esc cancels"

    def test_the_row_is_shown(self) -> None:
        assert _seen(["o"]).row_shown

    def test_upper_o_opens_the_row_too(self) -> None:
        assert _seen(["O"]).row_shown

    def test_the_keys_of_the_view_type_their_letters_in_it(self) -> None:
        assert _seen(["o", "j", "d", "x", "u", "q"]).row_value == "jdxuq"

    def test_the_keys_of_the_view_move_nothing_and_save_nothing_while_it_is_open(self) -> None:
        seen = _seen(["o", "j", "d", "d", "J"])
        assert (seen.saved, seen.lists) == ((), "> Trips\n  Empty")

    def test_enter_adds_the_task_list_below_selected_and_saves_once(self) -> None:
        seen = _seen(["o", "F", "r", "enter"])
        assert (seen.lists, len(seen.saved)) == ("  Trips\n> Fr\n  Empty", 1)

    def test_upper_o_adds_it_above(self) -> None:
        assert _seen(["O", "F", "r", "enter"]).lists == "> Fr\n  Trips\n  Empty"

    def test_the_row_closes_after_enter(self) -> None:
        assert not _seen(["o", "F", "enter"]).row_shown

    def test_the_new_task_list_shows_no_task(self) -> None:
        assert _seen(["o", "F", "enter"]).tasks == ""

    def test_the_focus_stays_on_the_task_lists(self) -> None:
        assert _seen(["o", "F", "enter"]).focus == "lists"

    def test_escape_closes_the_row_and_adds_nothing(self) -> None:
        seen = _seen(["o", "F", "escape"])
        assert (seen.row_shown, seen.saved, seen.lists) == (False, (), "> Trips\n  Empty")

    def test_enter_on_an_empty_title_adds_nothing(self) -> None:
        assert _seen(["o", "enter"]).saved == ()

    def test_enter_on_a_title_of_spaces_adds_nothing(self) -> None:
        assert _seen(["o", "space", "space", "enter"]).saved == ()

    def test_a_save_that_fails_says_so_and_leaves_the_task_lists(self) -> None:
        seen = _seen(["o", "F", "enter"], full=True)
        assert (seen.line, seen.lists) == (_UNSAVED_LINE, "> Trips\n  Empty")

    def test_o_in_a_store_with_no_task_list_adds_its_first(self) -> None:
        assert _seen(["o", "F", "enter"], Store()).lists == "> F"

    def test_o_with_the_focus_on_the_tasks_still_adds_a_task(self) -> None:
        seen = _seen(["l", "o", "F", "enter"])
        assert seen.tasks == "  [ ] a\n> [ ] F\n  [ ] b"

    def test_o_with_the_focus_on_the_detail_opens_no_row(self) -> None:
        assert not _seen(["l", "l", "o"]).row_shown


class TestDDOnATaskListWithNoTask:
    def test_the_task_list_is_removed_at_once(self) -> None:
        assert _seen([*_TO_EMPTY, *_DD]).lists == "> Trips"

    def test_nothing_is_asked(self) -> None:
        assert not _seen([*_TO_EMPTY, *_DD]).ask_shown

    def test_one_store_is_saved(self) -> None:
        assert len(_seen([*_TO_EMPTY, *_DD]).saved) == 1

    def test_a_single_d_saves_nothing_and_asks_nothing(self) -> None:
        seen = _seen([*_TO_EMPTY, "d"])
        assert (seen.saved, seen.ask_shown) == ((), False)

    def test_a_first_d_is_used_up_by_the_next_key(self) -> None:
        assert _seen([*_TO_EMPTY, "d", "k", "d"]).saved == ()

    def test_a_save_that_fails_says_so_and_keeps_the_task_list(self) -> None:
        seen = _seen([*_TO_EMPTY, *_DD], full=True)
        assert (seen.line, seen.lists) == (_UNSAVED_LINE, "  Trips\n> Empty")

    def test_dd_in_a_store_with_no_task_list_arms_nothing(self) -> None:
        assert _seen(["d", "o"], Store()).row_shown


class TestDDOnATaskListWithTasks:
    def test_the_bottom_row_asks_the_question(self) -> None:
        seen = _seen(_DD)
        assert (seen.ask, seen.ask_shown) == (_ASK, True)

    def test_the_row_of_the_title_stays_closed(self) -> None:
        assert not _seen(_DD).row_shown

    def test_nothing_is_removed_or_saved_before_the_answer(self) -> None:
        seen = _seen(_DD)
        assert (seen.saved, seen.lists) == ((), "> Trips\n  Empty")

    def test_y_removes_the_task_list_and_saves_once(self) -> None:
        seen = _seen([*_DD, "y"])
        assert (seen.lists, len(seen.saved)) == ("> Empty", 1)

    def test_y_closes_the_question(self) -> None:
        assert not _seen([*_DD, "y"]).ask_shown

    def test_y_removes_the_tasks_with_it(self) -> None:
        assert _seen([*_DD, "y"]).saved[-1].lists == (_STORE.lists[1],)

    def test_y_is_counted_by_the_guard_of_the_pull(self) -> None:
        assert local_change_count(_seen([*_DD, "y"]).saved[-1]) == 3

    @pytest.mark.parametrize("key", ["n", "N", "Y", "escape", "enter", "space", "d", "j", "l", "u"])
    def test_any_other_key_keeps_it_and_closes_the_question(self, key: str) -> None:
        seen = _seen([*_DD, key])
        assert (seen.saved, seen.ask_shown, seen.lists) == ((), False, "> Trips\n  Empty")

    @pytest.mark.parametrize("key", ["j", "l", "o", "x"])
    def test_the_key_that_keeps_it_does_nothing_else(self, key: str) -> None:
        seen = _seen([*_DD, key])
        assert (seen.focus, seen.row_shown) == ("lists", False)

    def test_it_asks_once_a_second_y_does_nothing(self) -> None:
        assert len(_seen([*_DD, "y", "y"]).saved) == 1

    def test_it_asks_again_the_next_time(self) -> None:
        assert _seen([*_DD, "n", *_DD]).ask_shown

    def test_a_first_d_ended_by_another_key_asks_nothing(self) -> None:
        assert not _seen(["d", "j", "d"]).ask_shown

    def test_a_save_that_fails_says_so_and_keeps_the_task_list(self) -> None:
        seen = _seen([*_DD, "y"], full=True)
        assert (seen.line, seen.lists, seen.ask_shown) == (
            _UNSAVED_LINE,
            "> Trips\n  Empty",
            False,
        )

    def test_u_takes_the_removal_back(self) -> None:
        seen = _seen([*_DD, "y", "u"])
        assert (seen.lists, seen.saved[-1]) == ("> Trips\n  Empty", _STORE)

    def test_u_takes_the_task_list_added_back(self) -> None:
        seen = _seen(["o", "F", "enter", "u"])
        assert (seen.lists, seen.saved[-1]) == ("> Trips\n  Empty", _STORE)


class TestDDOffTheTaskLists:
    def test_with_the_focus_on_the_tasks_it_deletes_a_task_and_asks_nothing(self) -> None:
        seen = _seen(["l", *_DD])
        assert (seen.tasks, seen.ask_shown) == ("> [ ] b", False)

    def test_with_the_focus_on_the_detail_it_asks_and_saves_nothing(self) -> None:
        seen = _seen(["l", "l", *_DD])
        assert (seen.saved, seen.ask_shown) == ((), False)

    def test_d_types_its_letter_in_the_row_of_a_task_list(self) -> None:
        seen = _seen(["o", *_DD])
        assert (seen.row_value, seen.ask_shown) == ("dd", False)
