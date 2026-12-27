"""One column asks for its selected row at the width it is painted at, as the detail needs."""

import asyncio
from dataclasses import dataclass

import pytest
from textual.app import App, ComposeResult
from textual.geometry import Region
from textual.widgets import Static

from punchlist.view_app import ColumnText, RowAt

pytestmark = pytest.mark.view

_HEIGHT = 5


def _twelve(width: int) -> list[str]:
    """Twelve rows of any width: r01 to r12."""
    return [f"r{number:02d}" for number in range(1, 13)]


class _Harness(App[None]):
    """An app holding one column as wide as the terminal and as high as it, less its padding."""

    CSS = "ColumnText { width: 100%; height: 100%; padding: 0 1; }"

    def __init__(self, row: int | None, selected_at: RowAt) -> None:
        super().__init__()
        self._row = row
        self._selected_at = selected_at

    def compose(self) -> ComposeResult:
        yield ColumnText(_twelve, self._row, selected=0, selected_at=self._selected_at, id="column")


@dataclass(frozen=True)
class _Seen:
    """What the column painted: its rows, the text painted in reverse, the widths asked for."""

    rows: list[str]
    reversed: str
    widths: list[int]


def _seen(row: int | None, at: int) -> _Seen:
    """Open the column in a terminal 30 wide and five rows high, its selected row `at`."""
    widths: list[int] = []

    def selected_at(width: int) -> int:
        widths.append(width)
        return at

    async def drive() -> _Seen:
        app = _Harness(row, selected_at)
        async with app.run_test(size=(30, _HEIGHT)) as pilot:
            await pilot.pause()
            widget = app.query_one("#column", Static)
            outer = widget.outer_size
            strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
            rows = [strip.text[1:-1].rstrip() for strip in strips]
            painted = "".join(
                segment.text
                for strip in strips
                for segment in strip
                if segment.style is not None and segment.style.reverse
            )
            return _Seen([row for row in rows if row], painted.strip(), widths)

    return asyncio.run(drive())


class TestTheSelectedRowAskedAtTheWidth:
    def test_the_window_holds_the_row_it_gives(self) -> None:
        assert _seen(None, 10).rows == ["r07", "r08", "r09", "r10", "r11"]

    def test_a_highlighted_row_is_the_row_it_gives(self) -> None:
        assert _seen(0, 10).reversed == "r11"

    def test_no_row_is_highlighted_where_none_is_given(self) -> None:
        assert _seen(None, 10).reversed == ""

    def test_it_is_asked_at_the_width_inside_the_padding(self) -> None:
        assert 28 in _seen(None, 10).widths
