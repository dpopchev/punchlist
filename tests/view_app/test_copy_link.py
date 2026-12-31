"""g then y asks the terminal to copy a link, and only there does anything.

Through ViewApp with the test driver of Textual, which has no terminal: what the app asked the
terminal to copy is read as the clipboard of the app, so no clipboard is written. The data is
invented.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList, pulled_store
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.model

_FIRST = "https://example.invalid/first"
_SECOND = "https://example.invalid/second"
_TASK = Task(
    "a",
    "Alpha",
    f"{_FIRST} {_SECOND}",
    TaskStatus.NEEDS_ACTION,
    None,
    None,
    "",
    None,
    "1",
    False,
    (),
)
_STORE = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), (_TASK,)),)))


@dataclass(frozen=True)
class _Seen:
    """What the keys left: the text the terminal was asked to copy, the addresses handed to the
    opener, the row under the columns and the stores saved."""

    asked: str
    opened: tuple[str, ...]
    line: str
    saved: tuple[Store, ...]


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store, press the keys, and return what was asked, said and saved."""
    opened: list[str] = []
    saved: list[Store] = []

    def open_link(address: str) -> bool:
        opened.append(address)
        return True

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n", open_link=open_link)
        async with app.run_test() as pilot:
            await pilot.press(*keys)
            await pilot.pause()
            line = str(app.query_one("#sync", Static).render())
            return _Seen(app.clipboard, tuple(opened), line, tuple(saved))

    return asyncio.run(drive())


def test_the_row_says_the_terminal_was_asked_and_names_the_address() -> None:
    assert _scenario(["l", "g", "y"]).line == f"Asked the terminal to copy {_FIRST}"


def test_no_browser_is_opened() -> None:
    assert _scenario(["l", "g", "y"]).opened == ()


def test_nothing_is_saved() -> None:
    assert _scenario(["l", "g", "y"]).saved == ()


def test_with_the_focus_on_the_task_lists_nothing_is_asked() -> None:
    assert _scenario(["g", "y"]).asked == ""


def test_behind_the_panel_of_the_keys_nothing_is_asked() -> None:
    assert _scenario(["l", "question_mark", "g", "y"]).asked == ""


def test_the_count_is_dropped_once_it_was_read() -> None:
    assert _scenario(["l", "2", "g", "y", "g", "y"]).asked == _FIRST


def test_y_with_no_g_before_it_asks_nothing() -> None:
    assert _scenario(["l", "y"]).asked == ""
