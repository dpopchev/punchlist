"""The shell of the view over o and O: the row at the bottom, Enter, Esc and the keys typed."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import count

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


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store((StoredList(TaskList("l1", "Trips", ""), (_task("a", "10"), _task("b", "20"))),))
_SYNC_LINE = "Local only: no sync is set up."
_UNSAVED_LINE = "The change could not be saved: disk full. The store is as it was."
_TO_A = ["l"]


@dataclass(frozen=True)
class _Seen:
    """The screen after the keys: the tasks, the line, the row at the bottom and what was saved."""

    tasks: str
    line: str
    row_shown: bool
    row_value: str
    row_focused: bool
    row_y: int
    line_y: int
    height: int
    saved: tuple[Store, ...]
    asked: int


def _seen(
    keys: Sequence[str],
    store: Store = _STORE,
    *,
    full: bool = False,
    pasted: str = "",
    then: Sequence[str] = (),
) -> _Seen:
    """Run the app with a fake save and a counting id, press the keys, and read the screen.

    With `full` the first save fails, as a disk that is full does. The text `pasted` is inserted
    in the row, as a paste does, after the keys, and the keys `then` are pressed after it.
    """
    saved: list[Store] = []
    numbers = count(1)

    def save(stored: Store) -> None:
        saved.append(stored)
        if full and len(saved) == 1:
            raise OSError("disk full")

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, save, lambda: f"n{next(numbers)}")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            row = app.query_one(TitleRow)
            if pasted:
                row.insert_text_at_cursor(pasted)
            await pilot.press(*then)
            await pilot.pause()
            return _Seen(
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#sync", Static).render()),
                row.display,
                row.value,
                app.focused is row,
                row.region.y,
                app.query_one("#sync", Static).region.y,
                app.size.height,
                tuple(saved),
                next(numbers) - 1,
            )

    return asyncio.run(drive())


def _focused_at_once(keys: Sequence[str]) -> bool:
    """Whether the row holds the focus the moment o is acted on, before any later key is read."""

    async def drive() -> bool:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda stored: None, lambda: "n")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            app.action_add_below()
            return app.focused is app.query_one(TitleRow)

    return asyncio.run(drive())


def _burst(keys: Sequence[str], before: Sequence[str] = ()) -> _Seen:
    """Press the keys `before` one by one, then post every key to the app at once, as a script does.

    The keys of a burst are read in the order they come: the letters of a title, then the Enter or
    the Esc that follows them. A key that follows the Enter or the Esc in the same burst is not
    read by the view.
    """
    saved: list[Store] = []
    numbers = count(1)

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: f"n{next(numbers)}")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*before)
            for key in keys:
                app.post_message(events.Key(key, key if len(key) == 1 else None))
            await pilot.pause()
            await pilot.pause()
            row = app.query_one(TitleRow)
            return _Seen(
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#sync", Static).render()),
                row.display,
                row.value,
                app.focused is row,
                row.region.y,
                app.query_one("#sync", Static).region.y,
                app.size.height,
                tuple(saved),
                next(numbers) - 1,
            )

    return asyncio.run(drive())


class TestTheRowIsClosedAtFirst:
    def test_it_is_not_shown(self) -> None:
        assert _seen([]).row_shown is False

    def test_it_has_not_the_focus(self) -> None:
        assert _seen([]).row_focused is False

    def test_j_moves_the_selection_as_before(self) -> None:
        assert _seen([*_TO_A, "j"]).tasks == "  [ ] a\n> [ ] b"


class TestOOpensTheRow:
    def test_o_shows_it(self) -> None:
        assert _seen([*_TO_A, "o"]).row_shown is True

    def test_capital_o_shows_it(self) -> None:
        assert _seen([*_TO_A, "O"]).row_shown is True

    def test_it_has_the_focus(self) -> None:
        assert _seen([*_TO_A, "o"]).row_focused is True

    def test_it_has_the_focus_at_once(self) -> None:
        assert _focused_at_once(_TO_A) is True

    def test_it_is_empty(self) -> None:
        assert _seen([*_TO_A, "o"]).row_value == ""

    def test_it_stands_on_the_last_row_of_the_screen(self) -> None:
        seen = _seen([*_TO_A, "o"])
        assert seen.row_y == seen.height - 1

    def test_the_line_of_the_sync_stands_just_above_it(self) -> None:
        seen = _seen([*_TO_A, "o"])
        assert seen.line_y == seen.row_y - 1

    def test_the_line_of_the_sync_is_the_same(self) -> None:
        assert _seen([*_TO_A, "o"]).line == _SYNC_LINE

    def test_it_asks_for_no_id_yet(self) -> None:
        assert _seen([*_TO_A, "o"]).asked == 0

    def test_o_with_the_focus_on_the_task_lists_does_not_show_it(self) -> None:
        assert _seen(["o"]).row_shown is False

    def test_o_with_the_focus_on_the_detail_does_not_show_it(self) -> None:
        assert _seen(["l", "l", "o"]).row_shown is False

    def test_o_in_a_store_with_no_task_list_does_not_show_it(self) -> None:
        assert _seen(["l", "o"], Store()).row_shown is False

    def test_o_on_a_task_list_with_no_task_shows_it(self) -> None:
        store = Store((StoredList(TaskList("l1", "Empty", ""), ()),))
        assert _seen(["l", "o"], store).row_shown is True


class TestWhileTheTitleIsTyped:
    def test_the_letters_stay_in_the_row(self) -> None:
        assert _seen([*_TO_A, "o", *"jkhlxqJKoO"]).row_value == "jkhlxqJKoO"

    def test_a_space_stays_in_the_row(self) -> None:
        assert _seen([*_TO_A, "o", "a", "space", "b"]).row_value == "a b"

    def test_the_selection_does_not_move(self) -> None:
        assert _seen([*_TO_A, "o", "j", "j"]).tasks == "> [ ] a\n  [ ] b"

    def test_the_row_keeps_the_focus(self) -> None:
        assert _seen([*_TO_A, "o", *"hlq"]).row_focused is True

    def test_nothing_is_saved(self) -> None:
        assert _seen([*_TO_A, "o", *"xJK"]).saved == ()

    def test_the_row_takes_a_text_of_the_limit_of_a_title(self) -> None:
        assert len(_seen([*_TO_A, "o"], pasted="a" * TITLE_LIMIT).row_value) == TITLE_LIMIT

    def test_the_row_does_not_take_a_text_over_the_limit(self) -> None:
        assert _seen([*_TO_A, "o"], pasted="a" * (TITLE_LIMIT + 1)).row_value == ""

    def test_the_row_takes_no_letter_over_the_limit(self) -> None:
        seen = _seen([*_TO_A, "o", "x"], pasted="a" * (TITLE_LIMIT - 1))
        assert len(seen.row_value) == TITLE_LIMIT


class TestEnter:
    def test_it_adds_the_task_below_the_selected_one(self) -> None:
        assert _seen([*_TO_A, "o", "N", "e", "w", "enter"]).tasks == "  [ ] a\n> [ ] New\n  [ ] b"

    def test_capital_o_adds_it_above(self) -> None:
        assert _seen([*_TO_A, "O", "N", "e", "w", "enter"]).tasks == "> [ ] New\n  [ ] a\n  [ ] b"

    def test_it_closes_the_row(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"]).row_shown is False

    def test_it_gives_the_keys_back_to_the_view(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"]).row_focused is False

    def test_it_saves_once(self) -> None:
        assert len(_seen([*_TO_A, "o", "N", "enter"]).saved) == 1

    def test_it_asks_for_one_id(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"]).asked == 1

    def test_the_task_has_the_id_the_effect_gave(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"]).saved[-1].lists[0].tasks[-1].id == "n1"

    def test_the_line_of_the_sync_is_the_same(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"]).line == _SYNC_LINE

    def test_a_key_pressed_just_after_it_moves_the_selection(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter", "k"]).tasks == "> [ ] a\n  [ ] N\n  [ ] b"

    def test_a_key_pressed_just_after_it_does_not_reach_the_row(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter", "j"]).row_value == ""

    def test_an_o_just_after_it_opens_the_row_again(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter", "o"]).row_shown is True

    def test_two_tasks_added_one_after_the_other_stand_in_that_order(self) -> None:
        keys = [*_TO_A, "o", "1", "enter", "o", "2", "enter"]
        assert _seen(keys).tasks == "  [ ] a\n  [ ] 1\n> [ ] 2\n  [ ] b"

    def test_two_tasks_get_two_ids(self) -> None:
        keys = [*_TO_A, "o", "1", "enter", "o", "2", "enter"]
        assert [task.id for task in _seen(keys).saved[-1].lists[0].tasks][-2:] == ["n1", "n2"]

    def test_a_title_of_the_limit_is_saved_whole(self) -> None:
        seen = _seen([*_TO_A, "o"], pasted="a" * TITLE_LIMIT, then=["enter"])
        assert len(seen.saved[-1].lists[0].tasks[-1].title) == TITLE_LIMIT


class TestEnterOnABlankTitle:
    def test_an_empty_title_saves_nothing(self) -> None:
        assert _seen([*_TO_A, "o", "enter"]).saved == ()

    def test_spaces_save_nothing(self) -> None:
        assert _seen([*_TO_A, "o", "space", "space", "enter"]).saved == ()

    def test_it_closes_the_row(self) -> None:
        assert _seen([*_TO_A, "o", "space", "enter"]).row_shown is False

    def test_it_asks_for_no_id(self) -> None:
        assert _seen([*_TO_A, "o", "enter"]).asked == 0

    def test_the_tasks_are_as_they_were(self) -> None:
        assert _seen([*_TO_A, "o", "enter"]).tasks == "> [ ] a\n  [ ] b"


class TestEsc:
    def test_it_closes_the_row(self) -> None:
        assert _seen([*_TO_A, "o", "N", "escape"]).row_shown is False

    def test_it_gives_the_keys_back_to_the_view(self) -> None:
        assert _seen([*_TO_A, "o", "N", "escape"]).row_focused is False

    def test_it_saves_nothing(self) -> None:
        assert _seen([*_TO_A, "o", "N", "escape"]).saved == ()

    def test_it_asks_for_no_id(self) -> None:
        assert _seen([*_TO_A, "o", "N", "escape"]).asked == 0

    def test_the_tasks_are_as_they_were(self) -> None:
        assert _seen([*_TO_A, "o", "N", "escape"]).tasks == "> [ ] a\n  [ ] b"

    def test_the_next_row_opens_empty(self) -> None:
        assert _seen([*_TO_A, "o", "N", "escape", "o"]).row_value == ""

    def test_with_no_row_open_it_does_nothing(self) -> None:
        assert _seen([*_TO_A, "escape"]).tasks == "> [ ] a\n  [ ] b"

    def test_j_after_it_moves_the_selection(self) -> None:
        assert _seen([*_TO_A, "o", "N", "escape", "j"]).tasks == "  [ ] a\n> [ ] b"


class TestASaveThatFails:
    def test_the_line_under_the_columns_says_the_change_was_not_saved(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"], full=True).line == _UNSAVED_LINE

    def test_the_tasks_stay_as_they_were(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"], full=True).tasks == "> [ ] a\n  [ ] b"

    def test_the_row_is_closed(self) -> None:
        assert _seen([*_TO_A, "o", "N", "enter"], full=True).row_shown is False

    def test_a_task_added_after_it_is_saved_and_gives_the_line_of_the_sync_back(self) -> None:
        keys = [*_TO_A, "o", "N", "enter", "o", "M", "enter"]
        assert _seen(keys, full=True).line == _SYNC_LINE


class TestKeysThatComeAtOnce:
    def test_the_letters_after_o_type_in_the_row(self) -> None:
        assert _burst([*"jkq"], before=[*"lo"]).row_value == "jkq"

    def test_the_letters_after_o_move_nothing(self) -> None:
        assert _burst([*"jjx"], before=[*"lo"]).tasks == "> [ ] a\n  [ ] b"

    def test_the_letters_after_o_save_nothing(self) -> None:
        assert _burst([*"jjx"], before=[*"lo"]).saved == ()

    def test_the_title_and_its_enter_save_the_task(self) -> None:
        assert _burst([*"New", "enter"], before=[*"lo"]).tasks == "  [ ] a\n> [ ] New\n  [ ] b"

    def test_the_title_and_its_enter_close_the_row(self) -> None:
        assert _burst([*"New", "enter"], before=[*"lo"]).row_shown is False

    def test_the_title_and_its_esc_save_nothing(self) -> None:
        assert _burst([*"jx", "escape"], before=[*"lo"]).saved == ()

    def test_the_letters_before_the_esc_move_nothing(self) -> None:
        assert _burst([*"jx", "escape"], before=[*"lo"]).tasks == "> [ ] a\n  [ ] b"

    def test_an_o_right_after_l_opens_the_row(self) -> None:
        assert _burst([*"lo"]).row_shown is True

    def test_the_title_and_its_enter_add_the_task_below_the_task_selected_at_o(self) -> None:
        assert (
            _burst([*"New", "enter"], before=[*"l", "j", "o"]).tasks
            == "  [ ] a\n  [ ] b\n> [ ] New"
        )
