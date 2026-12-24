"""Enter on the outline screen opens the detail of the selected task, with no terminal."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.app import App
from textual.widgets import Static

from punchlist.outline import Outline, outline_of, outline_tasks
from punchlist.outline_screen import OutlineScreen
from punchlist.task import Link, Task, TaskStatus

pytestmark = pytest.mark.edge


def _task(id: str, position: str, notes: str = "") -> Task:
    """An invented task whose title is its id."""
    link = (Link("a", "Map", "http://x.test/" + id),)
    return Task(id, id, notes, TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, link)


_TASKS = [_task("a", "1", "first note"), _task("b", "2", "second note")]


@dataclass(frozen=True)
class Seen:
    """What a scenario left: the text of the screen in front and the count of screens."""

    text: str
    screens: int


class _Host(App[None]):
    """An app that pushes the screen of the outline of the given tasks when it mounts."""

    def __init__(self, tasks: Sequence[Task]) -> None:
        super().__init__()
        self._given = tasks

    def on_mount(self) -> None:
        outline: Outline = outline_of(self._given)
        self.push_screen(OutlineScreen(outline, outline_tasks(self._given)))


def _scenario(tasks: Sequence[Task], keys: Sequence[str]) -> Seen:
    """Push the outline of the tasks, press the keys, and return what the screen in front showed."""

    async def drive() -> Seen:
        app = _Host(tasks)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            text = "".join(str(s.render()) for s in app.screen.query(Static))
            return Seen(text, len(app.screen_stack))

    return asyncio.run(drive())


def test_enter_shows_the_detail_of_the_first_task() -> None:
    assert _scenario(_TASKS, ["enter"]).text == (
        "Title: a\nNotes:\n  first note\nStatus: open\nLinks:\n  Map: http://x.test/a"
    )


def test_j_then_enter_shows_the_detail_of_the_second_task() -> None:
    assert _scenario(_TASKS, ["j", "enter"]).text == (
        "Title: b\nNotes:\n  second note\nStatus: open\nLinks:\n  Map: http://x.test/b"
    )


def test_h_from_the_detail_returns_with_the_same_row_marked() -> None:
    assert _scenario(_TASKS, ["j", "enter", "h"]).text == "  [ ] a\n> [ ] b"


def test_enter_puts_the_detail_over_the_tasks() -> None:
    assert _scenario(_TASKS, ["enter"]).screens == 3


def test_enter_on_an_outline_with_no_task_opens_no_screen() -> None:
    assert _scenario([], ["enter"]).screens == 2
