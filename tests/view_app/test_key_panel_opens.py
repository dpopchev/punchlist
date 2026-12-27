"""The shell of the view over ?: it opens the panel of the keys, or types its letter, or is used up.

Through ViewApp with the test driver of Textual, with a fake save that keeps what was saved. The
panel is the screen on top of the stack, the container with the id `keys-scroll` holding the
Static with the id `keys`; the view is the first screen, its bottom row the Input with the id
`title` and the question of a deletion the Static with the id `ask`.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.containers import VerticalScroll
from textual.widgets import Input, Static

from punchlist.keys import key_help_lines
from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), (_task("a", "10"), _task("b", "20"))),
        StoredList(TaskList("l2", "Empty", ""), ()),
    )
)
_HELP = "question_mark"


@dataclass(frozen=True)
class _Seen:
    """The screens after the keys: how many are stacked, the text of the panel and how far it is
    scrolled, the bottom row and the question of the view, and the saves."""

    screens: int
    panel: str | None
    scrolled: float | None
    row: str | None
    ask: str | None
    saved: tuple[Store, ...]


def _seen(keys: Sequence[str], size: tuple[int, int] = (80, 24)) -> _Seen:
    """Run the app with a fake save, press the keys one at a time, and read what is shown."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
            view = app.screen_stack[0]
            panels = list(app.screen.query("#keys").results(Static))
            boxes = list(app.screen.query("#keys-scroll").results(VerticalScroll))
            rows = [row for row in view.query("#title").results(Input) if row.display]
            asks = [row for row in view.query("#ask").results(Static) if row.display]
            return _Seen(
                len(app.screen_stack),
                str(panels[0].render()) if panels else None,
                boxes[0].scroll_y if boxes else None,
                rows[0].value if rows else None,
                str(asks[0].render()) if asks else None,
                tuple(saved),
            )

    return asyncio.run(drive())


class TestQuestionMarkOpensThePanel:
    def test_a_screen_stands_over_the_view(self) -> None:
        assert _seen([_HELP]).screens == 2

    def test_the_panel_shows_the_lines_of_the_list_of_keys(self) -> None:
        assert _seen([_HELP]).panel == "\n".join(key_help_lines())

    def test_it_opens_with_the_focus_on_the_tasks(self) -> None:
        assert _seen(["l", _HELP]).screens == 2

    def test_it_opens_with_the_focus_on_the_detail(self) -> None:
        assert _seen(["l", "l", _HELP]).screens == 2

    def test_it_closes_with_question_mark_and_opens_again(self) -> None:
        assert _seen([_HELP, _HELP, _HELP]).screens == 2

    def test_it_opens_again_at_the_top(self) -> None:
        keys = [_HELP, "j", "j", "escape", _HELP]
        assert _seen(keys, (80, 12)).scrolled == 0

    def test_a_key_of_the_view_acts_once_it_is_closed(self) -> None:
        assert _seen([_HELP, "escape", "l", "j", "x"]).saved != ()

    def test_x_saves_nothing_while_it_is_open(self) -> None:
        assert _seen(["l", _HELP, "x"]).saved == ()

    def test_two_d_save_nothing_while_it_is_open(self) -> None:
        assert _seen(["l", _HELP, "d", "d"]).saved == ()


class TestQuestionMarkWhereItOpensNothing:
    def test_it_types_its_letter_in_the_row_of_the_title(self) -> None:
        assert _seen(["l", "o", _HELP]).row == "?"

    def test_it_opens_no_panel_over_the_row(self) -> None:
        assert _seen(["l", "o", _HELP]).screens == 1

    def test_it_is_used_up_after_a_first_d(self) -> None:
        assert _seen(["l", "d", _HELP]).screens == 1

    def test_a_d_after_it_deletes_nothing(self) -> None:
        assert _seen(["l", "d", _HELP, "d"]).saved == ()

    def test_it_closes_the_question_of_dd(self) -> None:
        assert _seen(["d", "d", _HELP]).ask is None

    def test_it_opens_no_panel_over_the_question_of_dd(self) -> None:
        assert _seen(["d", "d", _HELP]).screens == 1

    def test_it_keeps_the_task_list_the_question_asked_about(self) -> None:
        assert _seen(["d", "d", _HELP]).saved == ()
