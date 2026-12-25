"""The criterion of S-0016: the selected row stays in sight in a column that holds more rows than
the terminal shows.

Through ViewApp with the test driver of Textual in a terminal of 80 by 12, where the frame leaves
each column 9 rows, pressing keys, never main(); the data is invented: 25 task lists, each with 30
tasks but the third, which holds 2.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.geometry import Region
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_UNTIL_THE_WINDOW = pytest.mark.xfail(
    strict=True, reason="S-0016: a column shows a window over its rows"
)

_ROWS = 9
_COLUMNS = ("lists", "tasks", "detail")


def _task(number: int) -> Task:
    """An invented task, its number in its title and its place."""
    return Task(
        f"t{number}",
        f"Task {number:02d}",
        "",
        TaskStatus.NEEDS_ACTION,
        None,
        None,
        "",
        None,
        f"{number:020d}",
        False,
        (),
    )


def _stored_list(number: int) -> StoredList:
    """An invented task list: 30 tasks, the third of the store only 2."""
    count = 2 if number == 3 else 30
    tasks = tuple(_task(task) for task in range(1, count + 1))
    return StoredList(TaskList(f"l{number}", f"List {number:02d}", ""), tasks)


_STORE = Store(tuple(_stored_list(number) for number in range(1, 26)))


@dataclass(frozen=True)
class _Seen:
    """What a scenario left on the screen: the rows of each column and what is in reverse."""

    lists: list[str]
    tasks: list[str]
    detail: list[str]
    reversed: tuple[str, str, str]


def _painted(widget: Static) -> tuple[list[str], str]:
    """The rows the column paints inside its padding, and the text of them drawn in reverse."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    start = 1 + bool(widget.styles.border_left[0])
    rows = [strip.text[start:-1].rstrip() for strip in strips]
    marked = "".join(
        segment.text
        for strip in strips
        for segment in strip
        if segment.style is not None and segment.style.reverse
    )
    return [row for row in rows if row], marked.strip()


def _scenario(keys: Sequence[str], smaller: int | None = None, more: Sequence[str] = ()) -> _Seen:
    """Open the view in 80 by 12, press the keys, make the terminal `smaller` rows high when given,
    press `more`, and read the columns."""

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None)
        async with app.run_test(size=(80, 12)) as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            if smaller is not None:
                await pilot.resize_terminal(80, smaller)
            if more:
                await pilot.press(*more)
            await pilot.pause()
            lists, tasks, detail = (app.query_one(f"#{name}", Static) for name in _COLUMNS)
            (lists_rows, lists_marked), (tasks_rows, tasks_marked) = (
                _painted(lists),
                _painted(tasks),
            )
            detail_rows, detail_marked = _painted(detail)
            return _Seen(
                lists_rows, tasks_rows, detail_rows, (lists_marked, tasks_marked, detail_marked)
            )

    return asyncio.run(drive())


@_UNTIL_THE_WINDOW
class TestTheFocusedColumnScrollsToKeepItsSelectedRowInSight:
    def test_a_task_list_past_the_last_row_shown_is_drawn_in_reverse(self) -> None:
        assert _scenario(["j"] * 15).reversed[0] == "> List 16"

    def test_a_task_past_the_last_row_shown_is_drawn_in_reverse(self) -> None:
        assert _scenario(["l", *["j"] * 15]).reversed[1] == "> [ ] Task 16"

    def test_the_window_moves_one_row_at_a_time_when_the_selection_leaves_it(self) -> None:
        assert _scenario(["j"] * 9).lists[0] == "  List 02"

    def test_k_scrolls_up_by_one_row_when_the_selection_leaves_the_window_above(self) -> None:
        assert _scenario(["j"] * 15 + ["k"] * 9).lists[0] == "> List 07"


@_UNTIL_THE_WINDOW
class TestTheSelectedRowIsShownAgainAfterTheTerminalIsMadeSmaller:
    def test_the_selected_task_list_is_drawn_in_reverse_at_the_next_key(self) -> None:
        assert _scenario(["j"] * 8, 6, ["j"]).reversed[0] == "> List 10"

    def test_the_selected_task_list_is_drawn_in_reverse_before_the_next_key(self) -> None:
        assert _scenario(["j"] * 8, 6).reversed[0] == "> List 09"


class TestWhatTheColumnsAlreadyKeep:
    """Held from the first Task: they pass on the columns as they are, and must still pass."""

    def test_the_task_lists_show_as_many_rows_as_the_column_is_high(self) -> None:
        assert len(_scenario(["j"] * 15).lists) == _ROWS

    def test_the_window_stays_while_the_selection_moves_inside_it(self) -> None:
        assert _scenario(["j"] * 8).lists[0] == "  List 01"

    def test_k_back_to_the_first_task_list_shows_the_first_rows(self) -> None:
        assert _scenario(["j"] * 15 + ["k"] * 15).lists[0] == "> List 01"

    def test_k_back_to_the_first_task_shows_the_first_rows(self) -> None:
        assert _scenario(["l", *["j"] * 15, *["k"] * 15]).tasks[0] == "> [ ] Task 01"

    def test_the_tasks_of_the_next_task_list_start_at_the_first_task(self) -> None:
        assert _scenario(["l", *["j"] * 15, "h", "j"]).tasks[0] == "> [ ] Task 01"

    def test_the_column_shows_as_many_rows_as_the_smaller_terminal_leaves_it(self) -> None:
        assert len(_scenario(["j"] * 8, 6).lists) == 3

    def test_the_task_lists_keep_their_window_while_the_tasks_scroll(self) -> None:
        shown = _scenario(["j"] * 15).lists
        assert _scenario(["j"] * 15 + ["l", *["j"] * 15]).lists[0] == shown[0]

    def test_the_detail_shows_its_first_line_while_the_tasks_scroll(self) -> None:
        assert _scenario(["l", *["j"] * 15]).detail[0] == "Title: Task 16"

    def test_a_column_that_fits_the_terminal_never_scrolls(self) -> None:
        assert _scenario(["j", "j", "l", "j"]).tasks == ["  [ ] Task 01", "> [ ] Task 02"]
