"""The criterion of S-0017: the view of punch shows the title of the selected task list and of the
selected task across its whole width, on the edges of one frame.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, never
main(); the data is invented. In that terminal the column of the task lists holds 13 cells, that
of the tasks 28 and that of the detail 29.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.geometry import Region
from textual.widget import Widget
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_LIST = "Weekend groceries for the invented market"
_TASK = "Plan the weekend trip to the lake house"
_SUBTASK = "Book the hotel near the station"
_LONG = (
    "A task list whose title is longer than the whole top edge of the frame, so that the frame "
    "has to cut it where its edge ends"
)


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", _LIST, ""),
            (
                _task("a", _TASK, "1"),
                _task("s", _SUBTASK, "1", parent="a"),
                _task("b", "Buy tickets", "2"),
            ),
        ),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "Post letter", "1"),)),
        StoredList(TaskList("l3", _LONG, ""), ()),
    )
)

_COLUMNS = ("lists", "tasks", "detail")


@dataclass(frozen=True)
class _Seen:
    """What a scenario left on the screen: the edges, the columns and what is highlighted."""

    top: str
    bottom: str
    lists: str
    tasks: str
    detail: str
    lists_reversed: str
    tasks_reversed: str
    detail_reversed: str
    lists_height: int
    detail_height: int
    frame_children: tuple[str | None, ...]
    dividers: tuple[str, ...]
    headings: tuple[str, ...]
    frame_bottom: int
    sync_top: int


def _reversed(widget: Static) -> str:
    """The text of the column drawn in reverse."""
    content = widget.render()
    spans = getattr(content, "spans", [])
    return "".join(str(content)[span.start : span.end] for span in spans if span.style == "reverse")


def _edge(frame: Widget, row: int) -> str:
    """The text of one row of the frame, its border included: 0 is the top edge, -1 the bottom."""
    outer = frame.outer_size
    return frame.render_lines(Region(0, 0, outer.width, outer.height))[row].text


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store in 80 by 24, press the keys and read the screen."""

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            lists, tasks, detail = (app.query_one(f"#{name}", Static) for name in _COLUMNS)
            frames = app.query("#frame")
            frame = frames.first() if frames else lists
            return _Seen(
                _edge(frame, 0) if frames else "no frame",
                _edge(frame, -1) if frames else "no frame",
                str(lists.render()),
                str(tasks.render()),
                str(detail.render()),
                _reversed(lists),
                _reversed(tasks),
                _reversed(detail),
                lists.get_content_height(app.size, app.size, lists.content_size.width),
                detail.get_content_height(app.size, app.size, detail.content_size.width),
                tuple(child.id for child in frame.children) if frames else (),
                tuple(widget.styles.border_left[0] for widget in (lists, tasks, detail)),
                tuple(
                    widget.border_title
                    for widget in (lists, tasks, detail)
                    if widget.border_title is not None
                ),
                frame.region.bottom if frames else 0,
                app.query_one("#sync", Static).region.y,
            )

    return asyncio.run(drive())


class TestOneFrameStandsAroundTheThreeColumns:
    def test_the_top_edge_shows_the_title_of_the_selected_task_list_whole(self) -> None:
        assert _scenario([]).top.startswith(f"╭─ {_LIST} ─")

    def test_the_bottom_edge_shows_the_title_of_the_selected_task_whole(self) -> None:
        assert _scenario([]).bottom.startswith(f"╰─ {_TASK} ─")

    def test_the_three_columns_are_the_children_of_the_frame(self) -> None:
        assert _scenario([]).frame_children == _COLUMNS

    def test_the_columns_after_the_first_are_divided_by_a_vertical_line(self) -> None:
        assert _scenario([]).dividers == ("", "solid", "solid")


class TestATitleLongerThanItsColumnIsOneRowCutWithAMark:
    def test_a_task_list_is_cut_to_its_column_with_the_mark(self) -> None:
        assert _scenario([]).lists.split("\n")[0] == "> Weekend gr…"

    def test_the_task_lists_stay_one_row_each(self) -> None:
        assert _scenario([]).lists_height == 3

    def test_a_task_is_cut_to_its_column_with_the_mark(self) -> None:
        assert _scenario([]).tasks.split("\n")[0] == "> [ ] Plan the weekend trip…"

    def test_the_indent_of_a_subtask_counts_against_the_width(self) -> None:
        assert _scenario([]).tasks.split("\n")[1] == "    [ ] Book the hotel near…"

    def test_a_title_longer_than_the_top_edge_is_cut_there_with_the_same_mark(self) -> None:
        assert _scenario(["j", "j"]).top.endswith("… ─╮")


class TestMovingTheSelectionChangesTheEdgesAtOnce:
    def test_another_task_list_is_on_the_top_edge(self) -> None:
        assert _scenario(["j"]).top.startswith("╭─ Errands ─")

    def test_another_task_is_on_the_bottom_edge(self) -> None:
        assert _scenario(["l", "j"]).bottom.startswith(f"╰─ {_SUBTASK} ─")

    def test_a_task_list_with_no_task_leaves_the_bottom_edge_with_no_title(self) -> None:
        assert _scenario(["j", "j"]).bottom.strip("╰─╯") == ""


class TestTheFocusedColumnIsToldApartByItsSelectedRow:
    def test_the_selected_task_list_is_drawn_in_reverse_with_the_focus_on_the_task_lists(
        self,
    ) -> None:
        assert _scenario([]).lists_reversed == "> Weekend gr…"

    def test_the_selected_task_is_drawn_in_reverse_with_the_focus_on_the_tasks(self) -> None:
        assert _scenario(["l"]).tasks_reversed == "> [ ] Plan the weekend trip…"

    def test_the_selected_task_list_keeps_its_mark_with_the_focus_on_the_tasks(self) -> None:
        assert _scenario(["l"]).lists.split("\n")[0] == "> Weekend gr…"

    def test_the_first_row_of_the_detail_is_drawn_in_reverse_with_the_focus_on_it(self) -> None:
        assert _scenario(["l", "l"]).detail_reversed == "Title: Plan the weekend trip"

    def test_the_line_of_the_sync_stays_under_the_frame(self) -> None:
        seen = _scenario([])
        assert seen.sync_top == seen.frame_bottom


class TestWhatThePlainColumnsAlreadyKeep:
    """Held from the first Task: they pass on the three bordered columns and on the frame."""

    def test_no_column_carries_a_heading(self) -> None:
        assert _scenario([]).headings == ()

    def test_the_detail_still_shows_the_title_of_the_task_whole(self) -> None:
        assert " ".join(_scenario([]).detail.split("\n")[:2]) == f"Title: {_TASK}"

    def test_no_task_is_drawn_in_reverse_with_the_focus_on_the_task_lists(self) -> None:
        assert _scenario([]).tasks_reversed == ""

    def test_no_task_list_is_drawn_in_reverse_with_the_focus_on_the_tasks(self) -> None:
        assert _scenario(["l"]).lists_reversed == ""

    def test_the_detail_wraps_the_title_on_a_second_row(self) -> None:
        assert _scenario([]).detail.split("\n")[1] == "to the lake house"

    def test_the_detail_is_as_high_as_its_rows_the_notes_and_the_due_date_included(self) -> None:
        assert _scenario([]).detail_height == 5
