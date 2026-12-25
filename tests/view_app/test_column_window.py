"""One column of the view shows a window over its rows, the selected row always in it."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from textual.app import App, ComposeResult
from textual.geometry import Region
from textual.widgets import Static

from punchlist.view_app import ColumnText

pytestmark = pytest.mark.view

_HEIGHT = 5


def _twelve(width: int) -> list[str]:
    """Twelve rows of any width: r01 to r12."""
    return [f"r{number:02d}" for number in range(1, 13)]


class _Harness(App[None]):
    """An app holding one column as wide as the terminal and as high as it, less its padding."""

    CSS = "ColumnText { width: 100%; height: 100%; padding: 0 1; }"

    def __init__(self, row: int | None, selected: int | None) -> None:
        super().__init__()
        self._row = row
        self._selected = selected

    def compose(self) -> ComposeResult:
        yield ColumnText(_twelve, self._row, selected=self._selected, id="column")


@dataclass(frozen=True)
class _Seen:
    """What the column painted: its rows and the text painted in reverse."""

    rows: list[str]
    reversed: str


def _read(widget: Static) -> _Seen:
    """The rows the column painted, without its padding, and the part painted in reverse."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    rows = [strip.text[1:-1].rstrip() for strip in strips]
    painted = "".join(
        segment.text
        for strip in strips
        for segment in strip
        if segment.style is not None and segment.style.reverse
    )
    return _Seen([row for row in rows if row], painted.strip())


def _seen(row: int | None, selected: int | None) -> _Seen:
    """Open the column in a terminal five rows high and read it."""

    async def drive() -> _Seen:
        app = _Harness(row, selected)
        async with app.run_test(size=(30, _HEIGHT)) as pilot:
            await pilot.pause()
            return _read(app.query_one("#column", Static))

    return asyncio.run(drive())


def _after(act: Callable[[ColumnText], None], row: int | None, selected: int | None) -> _Seen:
    """Open the column in a terminal five rows high, act on it, wait and read it."""

    async def drive() -> _Seen:
        app = _Harness(row, selected)
        async with app.run_test(size=(30, _HEIGHT)) as pilot:
            await pilot.pause()
            act(app.query_one("#column", ColumnText))
            await pilot.pause()
            return _read(app.query_one("#column", Static))

    return asyncio.run(drive())


def _resized(row: int | None, selected: int | None, height: int) -> _Seen:
    """Open the column in a terminal eight rows high, make it `height` rows high and read it."""

    async def drive() -> _Seen:
        app = _Harness(row, selected)
        async with app.run_test(size=(30, 8)) as pilot:
            await pilot.pause()
            await pilot.resize_terminal(30, height)
            await pilot.pause()
            return _read(app.query_one("#column", Static))

    return asyncio.run(drive())


class TestTheRowsShownAreAWindowOverTheRows:
    def test_a_selected_row_past_the_last_row_shown_brings_the_window_down_to_it(self) -> None:
        assert _seen(7, 7).rows == ["r04", "r05", "r06", "r07", "r08"]

    def test_the_selected_row_is_the_one_drawn_in_reverse_in_the_window(self) -> None:
        assert _seen(7, 7).reversed == "r08"

    def test_a_window_follows_the_selected_row_without_highlighting_one(self) -> None:
        assert _seen(None, 7).rows[-1] == "r08"

    def test_no_row_is_drawn_in_reverse_when_none_is_highlighted(self) -> None:
        assert _seen(None, 7).reversed == ""

    def test_the_first_rows_are_shown_for_the_first_row_selected(self) -> None:
        assert _seen(0, 0).rows == ["r01", "r02", "r03", "r04", "r05"]

    def test_with_no_selected_row_given_the_rows_are_shown_from_the_top(self) -> None:
        assert _seen(7, None).rows[0] == "r01"

    def test_the_window_moves_down_when_the_column_is_shown_a_row_below_it(self) -> None:
        shown = _after(lambda column: column.show(_twelve, 5, selected=5), 0, 0)
        assert shown.rows[0] == "r02"

    def test_the_window_stays_when_the_column_is_shown_a_row_inside_it(self) -> None:
        shown = _after(lambda column: column.show(_twelve, 3, selected=3), 5, 5)
        assert shown.rows[0] == "r02"

    def test_the_window_moves_up_when_the_column_is_shown_a_row_above_it(self) -> None:
        shown = _after(lambda column: column.show(_twelve, 1, selected=1), 7, 7)
        assert shown.rows[0] == "r02"

    def test_the_selected_row_is_still_shown_after_the_terminal_is_made_smaller(self) -> None:
        assert _resized(5, 5, 3).rows == ["r04", "r05", "r06"]

    def test_the_row_drawn_in_reverse_is_still_shown_after_the_terminal_is_made_smaller(
        self,
    ) -> None:
        assert _resized(5, 5, 3).reversed == "r06"
