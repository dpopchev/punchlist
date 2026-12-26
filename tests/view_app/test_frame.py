"""The frame of the view carries the titles of the selected task list and task on its edges."""

import asyncio
from collections.abc import Sequence

import pytest
from textual.geometry import Region
from textual.widget import Widget
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(id: str, title: str, position: str) -> Task:
    """An invented task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Weekend groceries", ""),
            (_task("a", "Buy tickets", "1"), _task("b", "Pack the bags", "2")),
        ),
        StoredList(TaskList("l2", "Errands", ""), ()),
    )
)


def _rows(store: Store, keys: Sequence[str], size: tuple[int, int]) -> tuple[str, str, str]:
    """Run the app, press the keys and return the top edge, the bottom edge and the task lists."""

    async def drive() -> tuple[str, str, str]:
        app = ViewApp(store, Sync.LOCAL_ONLY, lambda saved: None, lambda: "new")
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            frames = app.query("#frame")
            if not frames:
                return "no frame", "no frame", str(app.query_one("#lists", Static).render())
            frame: Widget = frames.first()
            outer = frame.outer_size
            strips = frame.render_lines(Region(0, 0, outer.width, outer.height))
            return strips[0].text, strips[-1].text, str(app.query_one("#lists", Static).render())

    return asyncio.run(drive())


_BRACKETS = Store(
    (
        StoredList(
            TaskList("l1", "[bold]Home[/bold]", ""), (_task("a", "[x] Plan [b]bold[/b]", "1"),)
        ),
    )
)


class TestSquareBracketsStayWhole:
    def test_a_style_pair_in_the_title_of_a_task_list_is_shown_whole_on_the_top_edge(self) -> None:
        assert _rows(_BRACKETS, [], (110, 24))[0].startswith("╭─ [bold]Home[/bold] ─")

    def test_a_style_pair_in_the_title_of_a_task_is_shown_whole_on_the_bottom_edge(self) -> None:
        assert _rows(_BRACKETS, [], (110, 24))[1].startswith("╰─ [x] Plan [b]bold[/b] ─")


class TestTheTitlesFollowTheKeys:
    def test_the_top_edge_names_the_task_list_after_it_is_moved_with_capital_j(self) -> None:
        assert _rows(_STORE, ["J"], (80, 24))[0].startswith("╭─ Weekend groceries ─")

    def test_the_bottom_edge_names_the_task_after_it_is_moved_with_capital_j(self) -> None:
        assert _rows(_STORE, ["l", "J"], (80, 24))[1].startswith("╰─ Buy tickets ─")

    def test_the_bottom_edge_follows_the_selected_task_after_k(self) -> None:
        assert _rows(_STORE, ["l", "j", "k"], (80, 24))[1].startswith("╰─ Buy tickets ─")


class TestAStoreWithNoTaskList:
    def test_the_top_edge_has_no_title(self) -> None:
        assert _rows(Store(), [], (80, 24))[0].strip("╭─╮") == ""

    def test_the_bottom_edge_has_no_title(self) -> None:
        assert _rows(Store(), [], (80, 24))[1].strip("╰─╯") == ""


class TestANarrowTerminal:
    def test_a_task_list_longer_than_its_column_is_cut_in_60_columns(self) -> None:
        assert _rows(_STORE, [], (60, 24))[2].split("\n")[0] == "> Weeken…"

    def test_a_title_longer_than_the_top_edge_is_cut_in_20_columns(self) -> None:
        assert _rows(_STORE, [], (20, 24))[0] == "╭─ Weekend groce… ─╮"
