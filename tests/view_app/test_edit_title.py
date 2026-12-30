"""The shell of the view over i: the row at the bottom holding a title, Enter, Esc and the keys."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual import events
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import TITLE_LIMIT
from punchlist.view_app import TitleRow, ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str, title: str = "") -> Task:
    """An invented open task whose title is `title`, its id when none is given."""
    return Task(
        id, title or id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ()
    )


_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), (_task("a", "10"), _task("b", "20"))),
        StoredList(TaskList("l2", "Empty", ""), ()),
    )
)
_SYNC_LINE = "Local only: no sync is set up."
_UNSAVED_LINE = "Change not saved, the store is as it was: disk full."
_TO_A = ["l"]


@dataclass(frozen=True)
class _Seen:
    """The screen after the keys: the columns, the line, the row at the bottom and the saves."""

    lists: str
    tasks: str
    line: str
    row_shown: bool
    row_value: str
    row_cursor: int
    row_selected: str
    row_hint: str
    row_focused: bool
    row_y: int
    line_y: int
    height: int
    saved: tuple[Store, ...]


def _seen(
    keys: Sequence[str],
    store: Store = _STORE,
    *,
    full: bool = False,
    pasted: str = "",
    then: Sequence[str] = (),
) -> _Seen:
    """Run the app with a fake save, press the keys, and read the screen.

    With `full` the first save fails, as a disk that is full does. The text `pasted` is given to the
    row as one Paste event, as a terminal gives a paste, after the keys, and the keys `then` are
    pressed after it.
    """
    saved: list[Store] = []

    def save(stored: Store) -> None:
        saved.append(stored)
        if full and len(saved) == 1:
            raise OSError("disk full")

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, save, lambda: "n")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            row = app.query_one(TitleRow)
            if pasted:
                app.post_message(events.Paste(pasted))
                await pilot.pause()
            await pilot.press(*then)
            await pilot.pause()
            return _Seen(
                str(app.query_one("#lists", Static).render()),
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#sync", Static).render()),
                row.display,
                row.value,
                row.cursor_position,
                row.selected_text,
                row.placeholder,
                app.focused is row,
                row.region.y,
                app.query_one("#sync", Static).region.y,
                app.size.height,
                tuple(saved),
            )

    return asyncio.run(drive())


def _long() -> Store:
    """A store whose task list holds a title over the limit of a title, as Google never gives."""
    return Store((StoredList(TaskList("l1", "T" * (TITLE_LIMIT + 6), ""), ()),))


def _focused_at_once(keys: Sequence[str]) -> bool:
    """Whether the row holds the focus the moment i is acted on, before any later key is read."""

    async def drive() -> bool:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda stored: None, lambda: "n")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            app.action_edit()
            return app.focused is app.query_one(TitleRow)

    return asyncio.run(drive())


class TestIOpensTheRow:
    def test_on_a_task_it_shows_the_row(self) -> None:
        assert _seen([*_TO_A, "i"]).row_shown is True

    def test_it_holds_the_title_of_the_selected_task(self) -> None:
        assert _seen([*_TO_A, "j", "i"]).row_value == "b"

    def test_on_a_task_list_it_holds_the_title_of_the_selected_one(self) -> None:
        assert _seen(["i"]).row_value == "Trips"

    def test_the_cursor_stands_at_the_end(self) -> None:
        assert _seen([*_TO_A, "i"]).row_cursor == 1

    def test_nothing_of_the_title_is_selected(self) -> None:
        assert _seen([*_TO_A, "i"]).row_selected == ""

    def test_it_has_the_focus(self) -> None:
        assert _seen([*_TO_A, "i"]).row_focused is True

    def test_it_has_the_focus_at_once(self) -> None:
        assert _focused_at_once(_TO_A) is True

    def test_it_stands_on_the_last_row_of_the_screen(self) -> None:
        seen = _seen([*_TO_A, "i"])
        assert seen.row_y == seen.height - 1

    def test_the_line_of_the_sync_stands_just_above_it(self) -> None:
        seen = _seen([*_TO_A, "i"])
        assert seen.line_y == seen.row_y - 1

    def test_it_saves_nothing(self) -> None:
        assert _seen([*_TO_A, "i"]).saved == ()

    def test_a_row_opened_by_o_is_empty_after_one_opened_by_i(self) -> None:
        assert _seen([*_TO_A, "i", "escape", "o"]).row_value == ""

    def test_a_row_opened_by_i_holds_the_title_after_one_opened_by_o(self) -> None:
        assert _seen([*_TO_A, "o", "escape", "i"]).row_value == "a"

    def test_the_hint_of_an_emptied_row_says_how_it_ends(self) -> None:
        assert _seen([*_TO_A, "i", "backspace"]).row_hint == "Title: Enter saves, Esc cancels"

    def test_the_hint_of_the_row_of_o_is_the_one_of_a_new_task(self) -> None:
        assert "new task" in _seen([*_TO_A, "o"]).row_hint

    def test_on_the_title_of_the_detail_it_shows_the_row_holding_the_title(self) -> None:
        assert _seen(["l", "l", "i"]).row_value == "a"

    def test_on_a_task_list_with_no_task_it_does_not_show_the_row(self) -> None:
        assert _seen(["j", "l", "i"]).row_shown is False

    def test_in_a_store_with_no_task_list_it_does_not_show_the_row(self) -> None:
        assert _seen(["i"], Store()).row_shown is False

    def test_a_title_over_the_limit_that_the_store_holds_opens_whole(self) -> None:
        assert len(_seen(["i"], _long()).row_value) == TITLE_LIMIT + 6

    def test_such_a_title_as_it_was_saves_nothing(self) -> None:
        assert _seen(["i", "enter"], _long()).saved == ()

    def test_such_a_title_takes_no_letter(self) -> None:
        assert len(_seen(["i", "x"], _long()).row_value) == TITLE_LIMIT + 6


class TestWhileTheTitleIsTyped:
    def test_the_letters_go_after_the_title(self) -> None:
        assert _seen([*_TO_A, "i", *"jkhlxqJKoOi"]).row_value == "ajkhlxqJKoOi"

    def test_the_selection_does_not_move(self) -> None:
        assert _seen([*_TO_A, "i", "j", "j"]).tasks == "> [ ] a\n  [ ] b"

    def test_the_row_keeps_the_focus(self) -> None:
        assert _seen([*_TO_A, "i", *"hlq"]).row_focused is True

    def test_nothing_is_saved(self) -> None:
        assert _seen([*_TO_A, "i", *"xJK"]).saved == ()

    def test_backspace_takes_the_last_letter_of_the_title(self) -> None:
        assert _seen([*_TO_A, "i", "backspace"]).row_value == ""

    def test_a_paste_over_the_limit_takes_the_room_left(self) -> None:
        seen = _seen([*_TO_A, "i"], pasted="p" * TITLE_LIMIT)
        assert seen.row_value == "a" + "p" * (TITLE_LIMIT - 1)


class TestEnter:
    def test_it_gives_the_task_the_title(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"]).tasks == "> [ ] a!\n  [ ] b"

    def test_it_gives_the_task_list_the_title(self) -> None:
        assert _seen(["i", "!", "enter"]).lists == "> Trips!\n  Empty"

    def test_it_closes_the_row(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"]).row_shown is False

    def test_it_gives_the_keys_back_to_the_view(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"]).row_focused is False

    def test_it_saves_once(self) -> None:
        assert len(_seen([*_TO_A, "i", "!", "enter"]).saved) == 1

    def test_the_saved_task_has_the_title(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"]).saved[-1].lists[0].tasks[0].title == "a!"

    def test_the_line_of_the_sync_is_the_same(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"]).line == _SYNC_LINE

    def test_a_key_pressed_just_after_it_moves_the_selection(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter", "j"]).tasks == "  [ ] a!\n> [ ] b"

    def test_a_key_pressed_just_after_it_does_not_reach_the_row(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter", "j"]).row_value == ""

    def test_an_i_just_after_it_opens_the_row_again(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter", "i"]).row_value == "a!"

    def test_a_title_as_it_was_saves_nothing(self) -> None:
        assert _seen([*_TO_A, "i", "enter"]).saved == ()

    def test_a_title_as_it_was_closes_the_row(self) -> None:
        assert _seen([*_TO_A, "i", "enter"]).row_shown is False

    def test_an_emptied_title_saves_nothing(self) -> None:
        assert _seen([*_TO_A, "i", "backspace", "enter"]).saved == ()

    def test_an_emptied_title_leaves_the_tasks(self) -> None:
        assert _seen([*_TO_A, "i", "backspace", "enter"]).tasks == "> [ ] a\n  [ ] b"

    def test_spaces_in_place_of_the_title_save_nothing(self) -> None:
        assert _seen([*_TO_A, "i", "backspace", "space", "enter"]).saved == ()

    def test_the_row_of_o_adds_a_task_after_an_edit(self) -> None:
        seen = _seen([*_TO_A, "i", "!", "enter", "o", "N", "enter"])
        assert [task.title for task in seen.saved[-1].lists[0].tasks] == ["a!", "b", "N"]


class TestEsc:
    def test_it_saves_nothing(self) -> None:
        assert _seen([*_TO_A, "i", "!", "escape"]).saved == ()

    def test_it_leaves_the_task(self) -> None:
        assert _seen([*_TO_A, "i", "!", "escape"]).tasks == "> [ ] a\n  [ ] b"

    def test_it_closes_the_row(self) -> None:
        assert _seen([*_TO_A, "i", "!", "escape"]).row_shown is False


class TestASaveThatFails:
    def test_the_line_says_it(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"], full=True).line == _UNSAVED_LINE

    def test_the_task_stays_as_it_was(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"], full=True).tasks == "> [ ] a\n  [ ] b"

    def test_the_task_list_stays_as_it_was(self) -> None:
        assert _seen(["i", "!", "enter"], full=True).lists == "> Trips\n  Empty"

    def test_the_row_is_closed(self) -> None:
        assert _seen([*_TO_A, "i", "!", "enter"], full=True).row_shown is False
