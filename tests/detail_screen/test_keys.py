"""The Textual screen of the detail of one task, driven by key presses with no terminal."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

import pytest
from textual.app import App
from textual.binding import Binding, BindingType
from textual.widgets import Static

from punchlist.detail_screen import DetailScreen
from punchlist.task import Task, TaskStatus

pytestmark = pytest.mark.edge

_TASK = Task(
    "t1", "[x] Plan", "a note", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ()
)


@dataclass(frozen=True)
class Seen:
    """What a scenario left: the text of the Static in front, the screens and the host's count."""

    text: str
    screens: int
    host_calls: int


class _Host(App[None]):
    """An app with a j binding of its own that counts, pushing the detail when it mounts."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("j", "count", "Count")]

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def on_mount(self) -> None:
        self.push_screen(DetailScreen(_TASK))

    def action_count(self) -> None:
        self.calls += 1


def _scenario(keys: Sequence[str]) -> Seen:
    """Push the detail of the invented task, press the keys, and return what was left."""

    async def drive() -> Seen:
        app = _Host()
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            statics = app.screen.query("#detail").results(Static)
            text = "".join(str(static.render()) for static in statics)
            return Seen(text, len(app.screen_stack), app.calls)

    return asyncio.run(drive())


def test_the_screen_shows_the_lines_of_the_task() -> None:
    assert _scenario([]).text == "Title: [x] Plan\nNotes:\n  a note\nStatus: open"


def test_h_leaves_the_screen() -> None:
    assert _scenario(["h"]).screens == 1


def test_j_on_the_detail_does_not_reach_the_host() -> None:
    assert _scenario(["j"]).host_calls == 0
