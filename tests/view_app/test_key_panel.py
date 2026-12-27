"""The shell of the view over the panel of the keys: it stands over the view and closes by a key.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, with a fake save that
keeps what was saved. The panel is the screen on top of the stack, pushed here as the key that
opens it will push it; the view is the first one. No key but those of the panel acts on the view.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Input, Static

from punchlist.keys import key_help_lines
from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import KeysScreen, ViewApp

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
    """The screens after the keys: how many are stacked, and how many after each key, the text of
    the panel, the view's tasks, its focused column, its bottom row, the saves and whether the app
    still runs."""

    screens: int
    stack: tuple[int, ...]
    panel: str | None
    tasks: str
    focus: str
    row: str | None
    saved: tuple[Store, ...]
    running: bool


def _seen(after: Sequence[str], before: Sequence[str] = ()) -> _Seen:
    """Run the app with a fake save, press `before`, push the panel, press `after` one at a time,
    and read what is shown."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test() as pilot:
            await pilot.pause()
            for key in before:
                await pilot.press(key)
            await app.push_screen(KeysScreen())
            await pilot.pause()
            stack: list[int] = []
            for key in after:
                await pilot.press(key)
                await pilot.pause()
                stack.append(len(app.screen_stack))
            view = app.screen_stack[0]
            panels = list(app.screen.query("#keys").results(Static))
            rows = [row for row in view.query("#title").results(Input) if row.display]
            columns = ("lists", "tasks", "detail")
            focus = [c for c in columns if view.query_one(f"#{c}").has_class("focused")]
            return _Seen(
                len(app.screen_stack),
                tuple(stack),
                str(panels[0].render()) if panels else None,
                str(view.query_one("#tasks", Static).render()),
                focus[0],
                rows[0].value if rows else None,
                tuple(saved),
                app.is_running,
            )

    return asyncio.run(drive())


class TestThePanelStandsOverTheView:
    def test_a_screen_stands_over_the_view(self) -> None:
        assert _seen([]).screens == 2

    def test_it_shows_the_lines_of_the_list_of_keys(self) -> None:
        assert _seen([]).panel == "\n".join(key_help_lines())

    def test_it_stands_over_the_tasks(self) -> None:
        assert _seen([], ["l"]).screens == 2

    def test_it_stands_over_the_detail(self) -> None:
        assert _seen([], ["l", "l"]).screens == 2


class TestTheKeysThatClose:
    def test_question_mark_closes_it(self) -> None:
        assert _seen([_HELP]).stack == (1,)

    def test_escape_closes_it(self) -> None:
        assert _seen(["escape"]).stack == (1,)

    def test_q_closes_it(self) -> None:
        assert _seen(["q"]).stack == (1,)

    def test_q_does_not_leave_the_app(self) -> None:
        assert _seen(["q"]).running

    def test_q_leaves_the_app_once_it_is_closed(self) -> None:
        assert not _seen(["escape", "q"]).running

    def test_no_panel_is_left_once_it_is_closed(self) -> None:
        assert _seen(["escape"]).panel is None


@pytest.mark.parametrize("key", ["x", "o", "O", "i", "J", "K", "u", "h", "l", "enter", "d", ">"])
class TestNoOtherKeyActsOnTheViewBehind:
    def test_the_panel_stays_open(self, key: str) -> None:
        assert _seen([key]).screens == 2

    def test_nothing_is_saved(self, key: str) -> None:
        assert _seen([key]).saved == ()

    def test_the_focus_stays(self, key: str) -> None:
        assert _seen([key], ["l"]).focus == "tasks"

    def test_no_row_opens_at_the_bottom(self, key: str) -> None:
        assert _seen([key], ["l"]).row is None


class TestAnArrowKeyDoesNothing:
    def test_down_leaves_the_panel_open(self) -> None:
        assert _seen(["down"]).screens == 2


class TestTwoDsBehindThePanelDeleteNothing:
    def test_nothing_is_saved(self) -> None:
        assert _seen(["d", "d"], ["l"]).saved == ()

    def test_the_tasks_stay(self) -> None:
        assert _seen(["d", "d"], ["l"]).tasks == "> [ ] a\n  [ ] b"


class TestTheViewIsAsItWasOnceThePanelIsClosed:
    def test_the_selected_task_is_kept(self) -> None:
        assert _seen(["h", "x", "escape"], ["l", "j"]).tasks == "  [ ] a\n> [ ] b"

    def test_the_focus_is_kept(self) -> None:
        assert _seen(["h", "x", "escape"], ["l", "j"]).focus == "tasks"

    def test_nothing_is_saved(self) -> None:
        assert _seen(["h", "x", "escape"], ["l", "j"]).saved == ()
