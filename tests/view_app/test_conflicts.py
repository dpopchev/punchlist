"""The shell of the view over c: it opens the panel of the conflicts that wait, and closes it.

Through ViewApp with the test driver of Textual, with a fake save that keeps what was saved. The
panel is the screen on top of the stack, the container with the id `conflict-scroll` holding the
Static with the id `conflict`; the view is the first screen, its bottom row the Input with the id
`title`, the question of a deletion the Static with the id `ask` and its line the Static with the
id `sync`.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, replace

import pytest
from textual.containers import VerticalScroll
from textual.widgets import Input, Static

from punchlist.store import Store, StoredList, pulled_store, with_retitled_task
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ALPHA, _BRAVO = _task("a", "Alpha", "1"), _task("b", "Bravo", "2")
_NOTES = " ".join(["word"] * 120) + " end"
# Notes of wide characters, a space after every seven, so no row of them is as wide as its room.
_WIDE = " ".join(["\u8a9e" * 7] * 30)


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_PULLED = pulled_store(Store(), _google(_ALPHA, _BRAVO))
_HELD = with_retitled_task(with_retitled_task(_PULLED, 0, 0, "Alpha here"), 0, 1, "Bravo here")
_READING = _google(replace(_ALPHA, title="Alpha at Google"), replace(_BRAVO, notes=_NOTES))
_WIDE_READING = _google(_ALPHA, replace(_BRAVO, notes=_WIDE))
_ALPHA_ROWS = (
    "Alpha (Errands): changed on this machine and at Google\n"
    "  ~ title      this machine  Alpha here\n"
    "               Google        Alpha at Google"
)


@dataclass(frozen=True)
class _Seen:
    """What the keys left: the screens stacked, the text of the panel and its title, how far it is
    scrolled, the rows its text is high, the line, the bottom row and the question of the view,
    the saves and whether the app runs."""

    screens: int
    panel: str | None
    title: str | None
    scrolled: float | None
    height: int | None
    line: str
    row: str | None
    ask: str | None
    saved: int
    running: bool


def _seen(
    keys: Sequence[str],
    reading: Store | None = _READING,
    held: Store = _HELD,
    size: tuple[int, int] = (80, 24),
) -> _Seen:
    """Run the app, press the keys one at a time, and read what is shown."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(held, Sync.GOOGLE_TASKS, saved.append, lambda: "n1", reading=reading)
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
            view = app.screen_stack[0]
            panels = list(app.screen.query("#conflict").results(Static))
            boxes = list(app.screen.query("#conflict-scroll").results(VerticalScroll))
            rows = [row for row in view.query("#title").results(Input) if row.display]
            asks = [row for row in view.query("#ask").results(Static) if row.display]
            return _Seen(
                len(app.screen_stack),
                str(panels[0].render()) if panels else None,
                str(boxes[0].border_title) if boxes else None,
                boxes[0].scroll_y if boxes else None,
                panels[0].size.height if panels else None,
                str(view.query_one("#sync", Static).render()),
                rows[0].value if rows else None,
                str(asks[0].render()) if asks else None,
                len(saved),
                app.is_running,
            )

    return asyncio.run(drive())


class TestTheLineUnderTheColumns:
    def test_it_says_how_many_conflicts_wait_after_the_sync(self) -> None:
        assert _seen([]).line == "Sync: Google Tasks. 2 conflicts with Google wait: c shows them."

    def test_with_no_reading_it_says_the_sync_alone(self) -> None:
        assert _seen([], None).line == "Sync: Google Tasks."

    def test_with_no_conflict_it_says_the_sync_alone(self) -> None:
        assert _seen([], held=_PULLED).line == "Sync: Google Tasks."

    def test_a_deletion_of_a_task_that_google_changed_leaves_the_conflict_counted(self) -> None:
        seen = _seen(["l", "d", "d"])
        assert (seen.saved, seen.line) == (
            1,
            "Sync: Google Tasks. 2 conflicts with Google wait: c shows them.",
        )

    def test_a_change_made_in_the_view_that_meets_one_of_google_is_counted_at_once(self) -> None:
        assert _seen(["l", "x"], held=_PULLED).line == (
            "Sync: Google Tasks. 1 conflict with Google waits: c shows it."
        )

    def test_a_change_taken_back_with_u_is_counted_no_more(self) -> None:
        seen = _seen(["l", "x", "u"], held=_PULLED)
        assert (seen.saved, seen.line) == (2, "Sync: Google Tasks.")


class TestCOpensThePanel:
    def test_it_shows_the_first_conflict_with_both_versions(self) -> None:
        assert _seen(["c"]).panel == _ALPHA_ROWS

    def test_its_title_says_which_one_of_how_many(self) -> None:
        assert _seen(["c"]).title == "Conflict 1 of 2"

    def test_it_opens_with_the_focus_on_the_detail(self) -> None:
        assert _seen(["l", "l", "c"]).screens == 2

    def test_the_text_is_as_high_as_the_rows_it_wraps_into(self) -> None:
        seen = _seen(["c", "j"])
        assert seen.height == len((seen.panel or "").split("\n"))

    def test_a_value_of_wide_characters_is_wrapped_into_rows_that_fit(self) -> None:
        rows = (_seen(["c"], _WIDE_READING, size=(80, 60)).panel or "").split("\n")
        # Of the 76 columns inside the box 47 hold the value: three words of 14 cells and 2 spaces.
        assert max(len(row) + row.count("\u8a9e") for row in rows) == 29 + 3 * 14 + 2

    def test_a_value_of_wide_characters_is_as_high_as_its_rows(self) -> None:
        seen = _seen(["c"], _WIDE_READING, size=(80, 60))
        assert (seen.title, seen.height) == ("Conflict 1 of 1", 14)


class TestTheKeysOfThePanel:
    def test_j_shows_the_next_conflict(self) -> None:
        assert _seen(["c", "j"]).title == "Conflict 2 of 2"

    def test_the_next_conflict_is_drawn(self) -> None:
        assert (_seen(["c", "j"]).panel or "").startswith("Bravo (Errands): ")

    def test_k_shows_the_one_before(self) -> None:
        assert _seen(["c", "j", "k"]).panel == _ALPHA_ROWS

    def test_ctrl_d_scrolls_a_conflict_higher_than_the_terminal(self) -> None:
        assert (_seen(["c", "j", "ctrl+d"], size=(80, 12)).scrolled or 0) > 0

    def test_ctrl_u_scrolls_it_back(self) -> None:
        down = _seen(["c", "j", "ctrl+d"], size=(80, 12))
        back = _seen(["c", "j", "ctrl+d", "ctrl+u"], size=(80, 12))
        assert (down.scrolled, back.scrolled) == (5, 0)

    def test_another_conflict_is_shown_from_its_first_row(self) -> None:
        seen = _seen(["c", "j", "ctrl+d", "k", "j"], size=(80, 12))
        assert (seen.title, seen.scrolled) == ("Conflict 2 of 2", 0)

    @pytest.mark.parametrize("key", ["c", "escape", "q"])
    def test_a_key_that_closes_it_leaves_the_view(self, key: str) -> None:
        opened, closed = _seen(["c"]).screens, _seen(["c", key]).screens
        assert (opened, closed) == (2, 1)

    def test_q_does_not_leave_the_app(self) -> None:
        opened, closed = _seen(["c"]), _seen(["c", "q"])
        assert (opened.screens, closed.running) == (2, True)

    @pytest.mark.parametrize("key", ["x", "u", "o", "i", "J", ">", "question_mark"])
    def test_no_other_key_acts_on_the_view_behind(self, key: str) -> None:
        seen = _seen(["l", "c", key])
        assert (seen.screens, seen.saved, seen.row) == (2, 0, None)


class TestCWhereItOpensNothing:
    def test_with_no_reading_nothing_opens(self) -> None:
        assert _seen(["c"], None).screens == 1

    def test_with_no_conflict_nothing_opens(self) -> None:
        assert _seen(["c"], held=_PULLED).screens == 1

    def test_it_types_its_letter_in_the_row_of_the_title(self) -> None:
        assert _seen(["l", "o", "c"]).row == "c"

    def test_it_is_used_up_after_a_first_d(self) -> None:
        assert _seen(["l", "d", "c"]).screens == 1

    def test_it_closes_the_question_of_dd_and_opens_nothing(self) -> None:
        seen = _seen(["d", "d", "c"])
        assert (seen.ask, seen.screens) == (None, 1)
