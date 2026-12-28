"""The criterion of S-0030: ? shows a panel of the keys of the view; a few keys close or scroll it.

Through ViewApp with the test driver of Textual, pressing keys, with a fake save that keeps what was
saved; never main(). The data is invented: Errands with Alpha and Bravo, and Cleared with no task.
The panel is the screen on top of the view that holds the Static with the id `keys` inside the
container with the id `keys-scroll`; the view is the first screen of the stack, its bottom row the
Input with the id `title` and the question of a deletion the Static with the id `ask`. A row of the
panel stands under two spaces, its keys in the next ten characters and what it does after them.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.containers import VerticalScroll
from textual.keys import key_to_character
from textual.widgets import Input, Static

from punchlist.store import Store, StoredList, pulled_store
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (_task("a", "Alpha", "10"), _task("b", "Bravo", "20")),
            ),
            StoredList(TaskList("l2", "Cleared", ""), ()),
        )
    ),
)
_QUESTION_MARK = "question_mark"
_SMALL = (80, 12)
_KEY_COLUMN = slice(2, 12)
_TEXT_COLUMN = 12


@dataclass(frozen=True)
class _View:
    """What the view behind the panel shows and holds: the columns, the top edge, the focused
    column, the bottom row, the question and the saves."""

    lists: str
    tasks: str
    detail: str
    top: str
    focused: str
    title: str | None
    ask: str | None
    saved: tuple[Store, ...]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the view, the text of the panel or none, whether a panel stood open
    after each key, how far it is scrolled, none without a panel, and whether the app runs."""

    view: _View
    panel: str | None
    opened: tuple[bool, ...]
    scrolled: float | None
    running: bool


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view, the first screen of the stack, shows."""
    return str(app.screen_stack[0].query_one(f"#{column}", Static).render())


def _view_of(app: ViewApp, saved: Sequence[Store]) -> _View:
    """Read the view, the first screen of the stack, as it is drawn."""
    screen = app.screen_stack[0]
    rows = [row for row in screen.query("#title").results(Input) if row.display]
    asks = [row for row in screen.query("#ask").results(Static) if row.display]
    focused = [
        column
        for column in ("lists", "tasks", "detail")
        if screen.query_one(f"#{column}").has_class("focused")
    ]
    return _View(
        _text(app, "lists"),
        _text(app, "tasks"),
        _text(app, "detail"),
        str(screen.query_one("#frame").border_title or ""),
        focused[0],
        rows[0].value if rows else None,
        str(asks[0].render()) if asks else None,
        tuple(saved),
    )


def _scenario(keys: Sequence[str], size: tuple[int, int] = (80, 24)) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            opened: list[bool] = []
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
                opened.append(len(app.screen_stack) > 1)
            await pilot.pause()
            panels = list(app.screen.query("#keys").results(Static))
            scrolls = list(app.screen.query("#keys-scroll").results(VerticalScroll))
            return _Seen(
                _view_of(app, saved),
                str(panels[0].render()) if panels else None,
                tuple(opened),
                scrolls[0].scroll_y if scrolls else None,
                app.is_running,
            )

    return asyncio.run(drive())


def _rows(panel: str) -> list[str]:
    """The rows of the panel, the lines that stand under two spaces."""
    return [line for line in panel.splitlines() if line.startswith("  ")]


def _unlisted(panel: str) -> list[str]:
    """The keys of the bindings of the app that no row of the panel names."""
    listed = {key for row in _rows(panel) for key in row[_KEY_COLUMN].split()}
    listed |= {char for key in listed for char in key}
    wanted = {_named(binding.key) for binding in ViewApp.BINDINGS if not isinstance(binding, tuple)}
    return sorted(wanted - listed)


def _named(key: str) -> str:
    """A key of a binding as the panel names it: a character, Enter, or a letter after Ctrl+."""
    if key == "enter":
        return "Enter"
    if key.startswith("ctrl+"):
        return "Ctrl+" + key.removeprefix("ctrl+")
    return key_to_character(key) or key


def _without_what_it_does(panel: str) -> list[str]:
    """The rows of the panel that say nothing after their keys."""
    return [row for row in _rows(panel) if not row[_TEXT_COLUMN:].strip()]


def _panel_of(keys: Sequence[str]) -> str:
    """The text of the panel the keys left open; a panel that is not open fails the test."""
    panel = _scenario(keys).panel
    assert panel is not None, "no panel is open"
    return panel


def _behind_small(keys: Sequence[str]) -> _View:
    """The view behind the panel in a small terminal; a panel that is not open fails the test."""
    seen = _scenario(keys, _SMALL)
    assert seen.panel is not None, "no panel is open"
    return seen.view


def _behind(keys: Sequence[str]) -> _View:
    """The view behind the panel the keys left open; a panel that is not open fails the test."""
    seen = _scenario(keys)
    assert seen.panel is not None, "no panel is open"
    return seen.view


_BEFORE_THE_PANEL = _scenario([]).view


class TestQuestionMarkShowsThePanel:
    def test_a_panel_is_shown(self) -> None:
        assert _scenario([_QUESTION_MARK]).panel is not None

    def test_it_is_shown_with_the_focus_on_the_tasks(self) -> None:
        assert _scenario(["l", _QUESTION_MARK]).panel is not None

    def test_it_is_shown_with_the_focus_on_the_detail(self) -> None:
        assert _scenario(["l", "l", _QUESTION_MARK]).panel is not None

    def test_every_key_of_the_view_has_a_row(self) -> None:
        assert _unlisted(_panel_of([_QUESTION_MARK])) == []

    def test_every_row_says_what_its_keys_do(self) -> None:
        assert _without_what_it_does(_panel_of([_QUESTION_MARK])) == []

    def test_the_panel_has_rows(self) -> None:
        assert len(_rows(_panel_of([_QUESTION_MARK]))) > 0

    def test_the_view_behind_it_is_as_it_was(self) -> None:
        assert _behind([_QUESTION_MARK]) == _BEFORE_THE_PANEL


class TestTheKeysThatClose:
    def test_question_mark_closes_it(self) -> None:
        assert _scenario([_QUESTION_MARK, _QUESTION_MARK]).opened == (True, False)

    def test_escape_closes_it(self) -> None:
        assert _scenario([_QUESTION_MARK, "escape"]).opened == (True, False)

    def test_q_closes_it(self) -> None:
        assert _scenario([_QUESTION_MARK, "q"]).opened == (True, False)

    def test_q_does_not_leave_the_app(self) -> None:
        assert _scenario([_QUESTION_MARK, "q"]).running

    def test_it_can_be_shown_again(self) -> None:
        keys = [_QUESTION_MARK, "escape", _QUESTION_MARK]
        assert _scenario(keys).panel is not None


class TestJAndKScroll:
    def test_j_scrolls_down(self) -> None:
        assert (_scenario([_QUESTION_MARK, "j"], _SMALL).scrolled or 0) > 0

    def test_j_and_k_scroll_back_to_the_top(self) -> None:
        assert _scenario([_QUESTION_MARK, "j", "j", "k", "k"], _SMALL).scrolled == 0

    def test_k_at_the_top_stays_there(self) -> None:
        assert _scenario([_QUESTION_MARK, "k"], _SMALL).scrolled == 0

    def test_an_arrow_key_scrolls_nothing(self) -> None:
        assert _scenario([_QUESTION_MARK, "down"], _SMALL).scrolled == 0

    def test_j_moves_nothing_behind_the_panel(self) -> None:
        assert _behind_small([_QUESTION_MARK, "j"]) == _BEFORE_THE_PANEL


@pytest.mark.parametrize("key", ["x", "o", "O", "i", "J", "K", "u", "h", "l", "enter", "d", ">"])
class TestNoOtherKeyActsOnTheViewBehind:
    def test_the_view_is_as_it_was(self, key: str) -> None:
        assert _behind([_QUESTION_MARK, key]) == _BEFORE_THE_PANEL

    def test_the_panel_stays_open(self, key: str) -> None:
        assert _scenario([_QUESTION_MARK, key]).panel is not None


class TestDDDeletesNothingBehindThePanel:
    def test_two_d_save_nothing(self) -> None:
        assert _behind([_QUESTION_MARK, "d", "d"]).saved == ()

    def test_two_d_leave_the_panel_open(self) -> None:
        assert _scenario([_QUESTION_MARK, "d", "d"]).panel is not None


class TestTheViewAfterTheClose:
    def test_the_selection_of_the_tasks_and_the_focus_are_kept(self) -> None:
        keys = ["l", "j", _QUESTION_MARK, "h", "x", "escape"]
        assert _scenario(keys).view == _scenario(["l", "j"]).view

    def test_the_field_selected_in_the_detail_is_kept(self) -> None:
        keys = ["l", "l", "j", _QUESTION_MARK, "h", "escape"]
        assert _scenario(keys).view == _scenario(["l", "l", "j"]).view

    def test_the_task_list_selected_is_kept(self) -> None:
        keys = ["j", _QUESTION_MARK, "k", "q", "escape"]
        assert _scenario(keys).view == _scenario(["j"]).view


class TestWhatHoldsBeforeThePanelToo:
    def test_the_keys_of_the_view_act_again_once_the_panel_is_closed(self) -> None:
        keys = ["l", _QUESTION_MARK, "escape", "j"]
        assert _scenario(keys).view == _scenario(["l", "j"]).view

    def test_q_leaves_the_app_once_the_panel_is_closed(self) -> None:
        assert not _scenario([_QUESTION_MARK, "escape", "q"]).running


class TestQuestionMarkWhereItOpensNothing:
    def test_it_types_its_letter_in_the_row_of_the_title(self) -> None:
        assert _scenario(["o", _QUESTION_MARK]).view.title == "?"

    def test_it_opens_no_panel_while_the_row_is_open(self) -> None:
        assert _scenario(["o", _QUESTION_MARK]).panel is None

    def test_it_is_used_up_after_a_first_d(self) -> None:
        assert _scenario(["l", "d", _QUESTION_MARK]).panel is None

    def test_a_d_after_it_only_arms_again_and_deletes_nothing(self) -> None:
        assert _scenario(["l", "d", _QUESTION_MARK, "d"]).view.saved == ()

    def test_it_only_closes_the_question_of_dd(self) -> None:
        assert _scenario(["d", "d", _QUESTION_MARK]).view.ask is None

    def test_it_keeps_the_task_list_the_question_asked_about(self) -> None:
        assert _scenario(["d", "d", _QUESTION_MARK]).view.saved == ()

    def test_it_opens_no_panel_over_the_question(self) -> None:
        assert _scenario(["d", "d", _QUESTION_MARK]).panel is None
