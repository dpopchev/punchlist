"""The criterion of B-0017: the key that reaches the view in one write after a first d is used up.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, a fake save that keeps
what was saved; never main(). The driver delivers a key and waits for the app to be idle before the
next one, which no terminal does, so the keys of one write are delivered here by `simulate_key`,
called for each of them with no wait between: all are in the queue of the app before the first is
read, as a read of a terminal that holds the whole burst leaves them. A key sent after the burst is
pressed on its own, in a write of its own. The data is invented: one task list with three open
tasks, the focus on the tasks, the first task selected.
"""

import asyncio

import pytest

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task at the top level."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30")),
            None,
        ),
    )
)


def _burst(keys: list[str], then: list[str]) -> tuple[list[str], str]:
    """Focus the tasks, deliver the keys in one burst, then press the keys of `then` one by one;
    give the titles of the last store saved and the title of the selected task at the end."""
    saved: list[Store] = []

    async def drive() -> str:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test() as pilot:
            await pilot.press("l")
            for key in keys:
                app.simulate_key(key)
            await pilot.pause()
            await pilot.press(*then)
            return str(app.query_one("#frame").border_subtitle or "")

    selected = asyncio.run(drive())
    kept = saved[-1] if saved else _STORE
    return ([t.title for t in kept.lists[0].tasks], selected)


class TestKeysOfOneWriteAfterAFirstD:
    def test_a_j_after_the_d_is_used_up_and_leaves_the_selection(self) -> None:
        assert _burst(["d", "j"], [])[1] == "Alpha"

    def test_a_single_d_after_the_burst_of_d_and_j_deletes_nothing(self) -> None:
        assert _burst(["d", "j"], ["d"])[0] == ["Alpha", "Bravo", "Charlie"]

    def test_a_single_d_after_the_burst_of_d_and_j_leaves_the_selection(self) -> None:
        assert _burst(["d", "j"], ["d"])[1] == "Alpha"

    def test_a_second_d_in_the_burst_deletes_the_selected_task(self) -> None:
        assert _burst(["d", "d"], [])[0] == ["Bravo", "Charlie"]

    def test_the_two_d_after_a_used_up_j_delete_the_selected_task(self) -> None:
        assert _burst(["d", "j", "d", "d"], [])[0] == ["Bravo", "Charlie"]
