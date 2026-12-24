"""The view of the task lists shows a title with square brackets whole, as it is stored."""

import asyncio
from collections.abc import Sequence

import pytest
from textual.widgets import Static

from punchlist.overview_app import OverviewApp
from punchlist.store import Store, StoredList
from punchlist.task_list import TaskList

pytestmark = pytest.mark.edge


def _store(titles: Sequence[str]) -> Store:
    """An invented store of task lists with the titles given, in order, and no task in them."""
    lists = tuple(
        StoredList(TaskList(f"l{index}", title, ""), ()) for index, title in enumerate(titles)
    )
    return Store(lists)


def _scenario(titles: Sequence[str], keys: Sequence[str]) -> str:
    """Run the app over the invented store, press the keys, and return the text of its Static."""

    async def drive() -> str:
        app = OverviewApp(_store(titles))
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            text = str(app.query_one("#lists", Static).render())
        return text

    return asyncio.run(drive())


def test_a_style_pair_in_brackets_is_shown_whole() -> None:
    assert _scenario(["[bold]Home[/bold]"], []) == "> [bold]Home[/bold]"


def test_a_done_mark_and_a_bold_pair_in_brackets_are_shown_whole() -> None:
    assert _scenario(["[x] Home [b]bold[/b]"], []) == "> [x] Home [b]bold[/b]"


def test_a_lone_opening_bracket_is_shown_whole() -> None:
    assert _scenario(["a [b"], []) == "> a [b"


def test_a_title_that_looks_like_a_link_is_shown_whole() -> None:
    assert (
        _scenario(["[link=https://example.invalid]Home[/link]"], [])
        == "> [link=https://example.invalid]Home[/link]"
    )


def test_a_title_that_looks_like_an_action_is_shown_whole() -> None:
    assert _scenario(["[@click=app.quit]Quit[/]"], []) == "> [@click=app.quit]Quit[/]"


def test_the_mark_of_a_selected_title_in_brackets_stays_in_front() -> None:
    assert _scenario(["Work", "[x] Home"], ["j"]) == "  Work\n> [x] Home"
