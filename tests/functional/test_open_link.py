"""The criterion of S-0062: g then x opens the link of the selected task in the browser.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys; never
main(). The opener is a callable of this test that records the address, so no browser is opened.
The data is invented. The task list holds a task whose notes hold a web address, a task Google
gave a link, a task with neither, and a task Google gave an address that is no web address.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList, pulled_store
from punchlist.sync import Sync
from punchlist.task import Link, Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = [
    pytest.mark.functional,
    pytest.mark.xfail(strict=True, reason="S-0062: the view has no key that opens a link yet"),
]

_IN_NOTES = "https://example.invalid/notes"
_OF_GOOGLE = "https://example.invalid/mail"
_REFUSED = "file:///invented/file"


def _task(id: str, title: str, position: str, notes: str = "", link: str = "") -> Task:
    """An invented open task, with the link Google gave it when one is named."""
    links = (Link("email", "", link),) if link else ()
    return Task(
        id, title, notes, TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, links
    )


_TASKS = (
    _task("a", "Alpha", "1", notes=f"Read {_IN_NOTES} first."),
    _task("b", "Bravo", "2", link=_OF_GOOGLE),
    _task("c", "Charlie", "3"),
    _task("d", "Delta", "4", link=_REFUSED),
)
_STORE = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),)))
_ALPHA = ["l"]
_BRAVO = ["l", "j"]
_CHARLIE = ["l", "j", "j"]
_DELTA = ["l", "j", "j", "j"]
_DETAIL = ["l"]
_GX = ["g", "x"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the addresses handed to the opener, the row under the columns and the
    stores saved."""

    opened: tuple[str, ...]
    line: str
    saved: tuple[Store, ...]


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store, press the keys, and return what was opened, said and saved."""
    opened: list[str] = []
    saved: list[Store] = []

    def open_link(address: str) -> bool:
        opened.append(address)
        return True

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n", open_link=open_link)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            line = str(app.query_one("#sync", Static).render())
            return _Seen(tuple(opened), line, tuple(saved))

    return asyncio.run(drive())


class TestAnAddressInTheNotes:
    def test_it_is_handed_to_the_browser(self) -> None:
        assert _scenario([*_ALPHA, *_GX]).opened == (_IN_NOTES,)

    def test_the_row_names_it(self) -> None:
        assert _IN_NOTES in _scenario([*_ALPHA, *_GX]).line

    def test_the_store_is_left_as_it_was(self) -> None:
        assert _scenario([*_ALPHA, *_GX]).saved == ()

    def test_it_is_opened_with_the_focus_on_the_detail(self) -> None:
        assert _scenario([*_ALPHA, *_DETAIL, *_GX]).opened == (_IN_NOTES,)


class TestALinkOfGoogle:
    def test_it_is_handed_to_the_browser(self) -> None:
        assert _scenario([*_BRAVO, *_GX]).opened == (_OF_GOOGLE,)

    def test_the_row_names_it(self) -> None:
        assert _OF_GOOGLE in _scenario([*_BRAVO, *_GX]).line


class TestATaskWithNoLink:
    def test_nothing_is_opened(self) -> None:
        assert _scenario([*_CHARLIE, *_GX]).opened == ()

    def test_the_row_says_the_task_has_no_link(self) -> None:
        assert _scenario([*_CHARLIE, *_GX]).line == "The task has no link."


class TestAnAddressThatIsNoWebAddress:
    def test_nothing_is_opened(self) -> None:
        assert _scenario([*_DELTA, *_GX]).opened == ()

    def test_the_row_says_it_is_not_opened(self) -> None:
        assert _scenario([*_DELTA, *_GX]).line.startswith("Not opened, not http or https: ")
