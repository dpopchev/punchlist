"""The shell of the view over the scroll keys of the detail: the column that starts at a top it is
given, and the keys that give it.

Through the column on its own, and through ViewApp with the test driver of Textual in 80 by 24,
where the detail has 21 rows; the task Charlie has notes of 60 lines, so its detail has 64 rows.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.geometry import Region
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ColumnText, ViewApp

pytestmark = pytest.mark.view

_HEIGHT = 5


def _twelve(width: int) -> list[str]:
    """Twelve rows of any width: r01 to r12."""
    return [f"r{number:02d}" for number in range(1, 13)]


class _Harness(App[None]):
    """An app holding one column as wide as the terminal and as high as it, less its padding."""

    CSS = "ColumnText { width: 100%; height: 100%; padding: 0 1; }"

    def __init__(self, top: int | None, selected: int) -> None:
        super().__init__()
        self._top = top
        self._selected = selected

    def compose(self) -> ComposeResult:
        yield ColumnText(_twelve, 0, selected=self._selected, top=self._top, id="column")


def _rows(widget: Static) -> list[str]:
    """The rows the widget paints inside its padding and its left border, the empty ones left
    out."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    start = 1 + bool(widget.styles.border_left[0])
    return [row for row in (strip.text[start:-1].rstrip() for strip in strips) if row]


def _column(top: int | None, selected: int = 0) -> tuple[list[str], int]:
    """The rows painted by a column of twelve rows five high, and the top it reports."""

    async def drive() -> tuple[list[str], int]:
        app = _Harness(top, selected)
        async with app.run_test(size=(30, _HEIGHT)) as pilot:
            await pilot.pause()
            widget = app.query_one("#column", ColumnText)
            return _rows(widget), widget.top

    return asyncio.run(drive())


class TestAColumnGivenATop:
    def test_it_starts_at_the_top_given(self) -> None:
        assert _column(4)[0] == ["r05", "r06", "r07", "r08", "r09"]

    def test_the_selected_row_out_of_the_window_does_not_bring_the_window_back(self) -> None:
        assert _column(4, selected=0)[0][0] == "r05"

    def test_a_top_past_the_last_place_stands_on_it(self) -> None:
        assert _column(30)[0] == ["r08", "r09", "r10", "r11", "r12"]

    def test_it_reports_the_top_it_shows(self) -> None:
        assert _column(4)[1] == 4

    def test_given_no_top_it_follows_the_selected_row(self) -> None:
        assert _column(None, selected=9)[0] == ["r06", "r07", "r08", "r09", "r10"]

    def test_given_no_top_it_reports_the_top_it_follows(self) -> None:
        assert _column(None, selected=9)[1] == 5


def _task(id: str, title: str, lines: int) -> Task:
    """An invented open task with notes of `lines` short lines."""
    notes = "\n".join(f"{title} note row {number:02d}" for number in range(1, lines + 1))
    return Task(id, title, notes, TaskStatus.NEEDS_ACTION, None, None, "", None, id, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""), (_task("1", "Charlie", 60), _task("2", "Delta", 1))
        ),
    )
)
_HALF_DOWN = "ctrl+d"
_ROW_DOWN = "ctrl+e"
_TO_DETAIL = ["l", "l"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the first row of the detail, whether the row at the bottom is open,
    and the number of saves."""

    first: str
    row_open: bool
    saves: int


def _seen(keys: Sequence[str]) -> _Seen:
    """Open the view in 80 by 24, press the keys, and read the first row painted by the detail."""
    saves: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saves.append, lambda: "new")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            row = app.query_one("#title")
            return _Seen(_rows(app.query_one("#detail", Static))[0], row.display, len(saves))

    return asyncio.run(drive())


class TestTheKeysThatScrollTheDetail:
    def test_ctrl_d_is_a_priority_binding_of_the_app(self) -> None:
        priority = {b.key for b in ViewApp.BINDINGS if isinstance(b, Binding) and b.priority}
        assert {"ctrl+d", "ctrl+u", "ctrl+e", "ctrl+y"} <= priority

    def test_ctrl_d_scrolls_the_detail_by_half_its_height(self) -> None:
        assert _seen([*_TO_DETAIL, _HALF_DOWN]).first == "  Charlie note row 09"

    def test_ctrl_e_scrolls_the_detail_by_one_row(self) -> None:
        assert _seen([*_TO_DETAIL, _ROW_DOWN]).first == "Notes:"

    def test_a_key_that_is_no_scroll_key_draws_the_selected_field_again(self) -> None:
        assert _seen([*_TO_DETAIL, _HALF_DOWN, "j", "k"]).first == "Notes:"

    def test_nothing_is_saved(self) -> None:
        assert _seen([*_TO_DETAIL, _HALF_DOWN, _ROW_DOWN]).saves == 0


class TestTheScrollKeysWhereTheKeysOfTheViewActNot:
    def test_they_scroll_nothing_while_the_row_at_the_bottom_is_open(self) -> None:
        assert _seen([*_TO_DETAIL, "i", _HALF_DOWN, _ROW_DOWN]).first == "Title: Charlie"

    def test_they_leave_the_row_at_the_bottom_open(self) -> None:
        assert _seen([*_TO_DETAIL, "i", _HALF_DOWN]).row_open is True

    def test_they_scroll_nothing_while_the_panel_of_the_keys_is_open(self) -> None:
        keys = [*_TO_DETAIL, "question_mark", _HALF_DOWN, "question_mark"]
        assert _seen(keys).first == "Title: Charlie"

    def test_they_are_used_up_as_the_key_after_a_first_d(self) -> None:
        assert _seen(["l", "d", _HALF_DOWN, "l"]).first == "Title: Charlie"

    def test_the_panel_keeps_the_scroll_the_view_had(self) -> None:
        keys = [*_TO_DETAIL, _HALF_DOWN, "question_mark", "question_mark"]
        assert _seen(keys).first == "  Charlie note row 09"
