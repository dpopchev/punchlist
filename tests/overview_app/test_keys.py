"""The Textual app of the overview, driven by key presses with no terminal."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.overview_app import OverviewApp
from punchlist.store import Store, StoredList
from punchlist.task_list import TaskList

pytestmark = pytest.mark.edge

_STORE = Store(
    (
        StoredList(TaskList("l1", "Home", ""), ()),
        StoredList(TaskList("l2", "Work", ""), ()),
    )
)


@dataclass(frozen=True)
class Seen:
    """What a scenario left: the text of the Static and the return code of the app."""

    text: str
    return_code: int | None


def _scenario(keys: Sequence[str]) -> Seen:
    """Run the app over the invented store, press the keys, and return what it showed."""

    async def drive() -> Seen:
        app = OverviewApp(_STORE)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            text = str(app.query_one("#lists", Static).render())
        return Seen(text, app.return_code)

    return asyncio.run(drive())


def test_the_first_screen_marks_the_first_title() -> None:
    assert _scenario([]).text == "> Home\n  Work"


def test_j_marks_the_second_title() -> None:
    assert _scenario(["j"]).text == "  Home\n> Work"


def test_j_twice_stops_at_the_last_title() -> None:
    assert _scenario(["j", "j"]).text == "  Home\n> Work"


def test_j_then_k_returns_to_the_first_title() -> None:
    assert _scenario(["j", "k"]).text == "> Home\n  Work"


def test_k_alone_stays_on_the_first_title() -> None:
    assert _scenario(["k"]).text == "> Home\n  Work"


def test_q_leaves_with_the_return_code_0() -> None:
    assert _scenario(["q"]).return_code == 0
