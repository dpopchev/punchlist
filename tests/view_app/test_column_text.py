"""One column of the view draws its rows at the width it has, one of them highlighted."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from textual.app import App, ComposeResult
from textual.geometry import Region
from textual.widgets import Static

from punchlist.view_app import ColumnText, RowsAt

pytestmark = pytest.mark.view


def _three(width: int) -> list[str]:
    """Three rows of any width."""
    return ["one", "two", "three"]


class _Harness(App[None]):
    """An app holding one column as wide as the terminal less its padding."""

    CSS = "ColumnText { width: 100%; height: 5; padding: 0 1; }"

    def __init__(self, rows_at: RowsAt, row: int | None) -> None:
        super().__init__()
        self._rows_at = rows_at
        self._row = row

    def compose(self) -> ComposeResult:
        yield ColumnText(self._rows_at, self._row, id="column")


@dataclass(frozen=True)
class _Seen:
    """What the column painted: its text and the text painted in reverse."""

    text: str
    reversed: str


def _read(widget: Static) -> _Seen:
    """The text the column painted, without its padding, and the part painted in reverse."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    text = "\n".join(strip.text[1:-1].rstrip() for strip in strips).rstrip("\n")
    painted = "".join(
        segment.text
        for strip in strips
        for segment in strip
        if segment.style is not None and segment.style.reverse
    )
    return _Seen(text, painted.strip())


def _seen(rows_at: RowsAt, row: int | None, *, width: int = 30) -> _Seen:
    """Open the column in a terminal `width` cells wide and read it."""

    async def drive() -> _Seen:
        app = _Harness(rows_at, row)
        async with app.run_test(size=(width, 8)) as pilot:
            await pilot.pause()
            return _read(app.query_one("#column", Static))

    return asyncio.run(drive())


def _after(act: Callable[[ColumnText], None], rows_at: RowsAt, *, width: int = 30) -> _Seen:
    """Open the column, act on it, wait for the screen and read it."""

    async def drive() -> _Seen:
        app = _Harness(rows_at, None)
        async with app.run_test(size=(width, 8)) as pilot:
            await pilot.pause()
            act(app.query_one("#column", ColumnText))
            await pilot.pause()
            return _read(app.query_one("#column", Static))

    return asyncio.run(drive())


def _resized(rows_at: RowsAt, before: int, after: int) -> _Seen:
    """Open the column `before` cells wide, resize the terminal to `after` and read it."""

    async def drive() -> _Seen:
        app = _Harness(rows_at, None)
        async with app.run_test(size=(before, 8)) as pilot:
            await pilot.pause()
            await pilot.resize_terminal(after, 8)
            await pilot.pause()
            return _read(app.query_one("#column", Static))

    return asyncio.run(drive())


class TestTheRowsAreAskedForAtTheWidthOfTheColumn:
    def test_the_rows_are_drawn_at_the_width_inside_the_padding(self) -> None:
        assert _seen(lambda width: ["x" * width], None).text == "x" * 28

    def test_the_rows_are_drawn_again_at_the_new_width_after_a_resize(self) -> None:
        assert _resized(lambda width: ["x" * width], 30, 20).text == "x" * 18

    def test_the_rows_are_drawn_again_when_the_column_is_shown_new_rows(self) -> None:
        assert _after(lambda column: column.show(lambda width: ["new"], None), _three).text == "new"


class TestTheHighlightedRow:
    def test_the_row_at_the_index_is_drawn_in_reverse(self) -> None:
        assert _seen(_three, 1).reversed == "two"

    def test_the_first_row_is_drawn_in_reverse_from_the_start_of_the_text(self) -> None:
        assert _seen(_three, 0).reversed == "one"

    def test_the_last_row_is_drawn_in_reverse_to_the_end_of_the_text(self) -> None:
        assert _seen(_three, 2).reversed == "three"

    def test_no_row_is_drawn_in_reverse_with_no_index(self) -> None:
        assert _seen(_three, None).reversed == ""

    def test_no_row_is_drawn_in_reverse_with_an_index_past_the_rows(self) -> None:
        assert _seen(_three, 3).reversed == ""

    def test_the_text_is_the_rows_joined_by_a_line_break(self) -> None:
        assert _seen(_three, 1).text == "one\ntwo\nthree"

    def test_the_highlight_moves_with_the_rows_shown(self) -> None:
        assert _after(lambda column: column.show(_three, 2), _three).reversed == "three"


class TestSquareBracketsStayWhole:
    def test_a_style_pair_in_a_row_is_drawn_whole(self) -> None:
        assert _seen(lambda width: ["[bold]x[/bold]"], None).text == "[bold]x[/bold]"
