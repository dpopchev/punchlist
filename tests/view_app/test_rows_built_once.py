"""A column shown new rows asks for them once, though it moves its window when it is shown them and
again when it is painted."""

import asyncio

import pytest
from textual.app import App, ComposeResult

from punchlist.view_app import ColumnText

pytestmark = pytest.mark.view


def _none(width: int) -> list[str]:
    """No row at any width."""
    return []


class _Harness(App[None]):
    """An app holding one column as wide as the terminal less its padding."""

    CSS = "ColumnText { width: 100%; height: 5; padding: 0 1; }"

    def compose(self) -> ComposeResult:
        yield ColumnText(_none, 0, selected=0, id="column")


def _widths_asked_after_showing() -> list[int]:
    """The widths the new rows were asked at, from the show to the screen painted."""
    widths: list[int] = []

    def rows_at(width: int) -> list[str]:
        widths.append(width)
        return ["one", "two"]

    async def drive() -> None:
        app = _Harness()
        async with app.run_test(size=(30, 8)) as pilot:
            await pilot.pause()
            app.query_one("#column", ColumnText).show(rows_at, 1, selected=1)
            await pilot.pause()

    asyncio.run(drive())
    return widths


def test_the_rows_shown_are_asked_for_once_at_the_width_of_the_column() -> None:
    assert _widths_asked_after_showing() == [28]
