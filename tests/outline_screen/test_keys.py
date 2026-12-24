"""The Textual screen of the outline, driven by key presses with no terminal."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.app import App
from textual.widgets import Static

from punchlist.outline import NO_TASKS, Outline, Row
from punchlist.outline_screen import OutlineScreen

pytestmark = pytest.mark.edge

_OUTLINE = Outline((Row("a", 0, False), Row("b", 1, True), Row("c", 0, False)))


@dataclass(frozen=True)
class Seen:
    """What a scenario left: the text of the Static in front and the count of screens."""

    text: str
    screens: int


class _Host(App[None]):
    """An app that pushes the screen of the outline when it mounts."""

    def __init__(self, outline: Outline) -> None:
        super().__init__()
        self._outline = outline

    def on_mount(self) -> None:
        self.push_screen(OutlineScreen(self._outline, ()))


def _scenario(outline: Outline, keys: Sequence[str]) -> Seen:
    """Push the screen over the outline, press the keys, and return what it showed."""

    async def drive() -> Seen:
        app = _Host(outline)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            statics = app.screen.query("#tasks").results(Static)
            text = "".join(str(static.render()) for static in statics)
            return Seen(text, len(app.screen_stack))

    return asyncio.run(drive())


_FIRST = "> [ ] a\n    [x] b\n  [ ] c"
_SECOND = "  [ ] a\n>   [x] b\n  [ ] c"
_THIRD = "  [ ] a\n    [x] b\n> [ ] c"


def test_the_first_screen_marks_the_first_row() -> None:
    assert _scenario(_OUTLINE, []).text == _FIRST


def test_j_marks_the_second_row() -> None:
    assert _scenario(_OUTLINE, ["j"]).text == _SECOND


def test_j_three_times_stops_on_the_last_row() -> None:
    assert _scenario(_OUTLINE, ["j", "j", "j"]).text == _THIRD


def test_j_then_k_returns_to_the_first_row() -> None:
    assert _scenario(_OUTLINE, ["j", "k"]).text == _FIRST


def test_k_alone_stays_on_the_first_row() -> None:
    assert _scenario(_OUTLINE, ["k"]).text == _FIRST


def test_an_empty_outline_shows_no_tasks() -> None:
    assert _scenario(Outline(), []).text == NO_TASKS


def test_h_leaves_the_screen() -> None:
    assert _scenario(_OUTLINE, ["h"]).screens == 1
