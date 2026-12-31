"""The keys g then x of the view app, a count before them, and the keys around them.

Through ViewApp with the test driver of Textual; the opener is a callable of this test that
records the address, so no browser is opened. The data is invented.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Input, Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view

_FIRST = "https://a.invalid"
_SECOND = "https://b.invalid"
_THIRD = "https://c.invalid"
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (
                Task(
                    "a",
                    "Alpha",
                    f"{_FIRST} {_SECOND} {_THIRD}",
                    TaskStatus.NEEDS_ACTION,
                    None,
                    None,
                    "",
                    None,
                    "1",
                    False,
                    (),
                ),
            ),
        ),
    )
)
_TASKS = ["l"]
_GX = ["g", "x"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the addresses opened, the line, the row of the title and the saves."""

    opened: tuple[str, ...]
    line: str
    title: str
    saved: int


def _scenario(keys: Sequence[str], *, takes: bool = True) -> _Seen:
    """Open the view, press the keys; the opener records the address and answers `takes`."""
    opened: list[str] = []
    saved: list[Store] = []

    def open_link(address: str) -> bool:
        opened.append(address)
        return takes

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n", open_link=open_link)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return _Seen(
                tuple(opened),
                str(app.screen_stack[0].query_one("#sync", Static).render()),
                app.screen_stack[0].query_one("#title", Input).value,
                len(saved),
            )

    return asyncio.run(drive())


@pytest.mark.parametrize(
    ("keys", "opened"),
    [
        (["g", "x"], (_FIRST,)),
        (["1", "g", "x"], (_FIRST,)),
        (["2", "g", "x"], (_SECOND,)),
        (["3", "g", "x"], (_THIRD,)),
        (["2", "g", "x", "g", "x"], (_SECOND, _FIRST)),
        (["2", "j", "g", "x"], (_FIRST,)),
        (["g", "2", "x"], ()),
        (["g", "j", "x"], ()),
        (["g", "g", "x"], ()),
        (["d", "g", "x"], ()),
        (["x"], ()),
    ],
)
def test_the_addresses_the_keys_open(keys: list[str], opened: tuple[str, ...]) -> None:
    assert _scenario([*_TASKS, *keys]).opened == opened


def test_g_then_x_marks_nothing_done() -> None:
    assert _scenario([*_TASKS, *_GX]).saved == 0


def test_x_after_it_marks_the_task_done_again() -> None:
    assert _scenario([*_TASKS, *_GX, "x"]).saved == 1


def test_a_count_past_the_links_opens_nothing() -> None:
    assert _scenario([*_TASKS, "9", *_GX]).line == "The task has 3 links, no link 9."


def test_an_opener_that_takes_nothing_is_said() -> None:
    assert _scenario([*_TASKS, *_GX], takes=False).line == f"No browser could open {_FIRST}"


def test_on_the_task_lists_nothing_is_opened() -> None:
    assert _scenario(_GX).opened == ()


def test_on_the_row_of_a_title_the_keys_type_their_characters() -> None:
    assert _scenario([*_TASKS, "o", "2", "g", "x"]).title == "2gx"


def test_behind_the_panel_of_the_keys_nothing_is_opened() -> None:
    assert _scenario([*_TASKS, "question_mark", *_GX]).opened == ()
