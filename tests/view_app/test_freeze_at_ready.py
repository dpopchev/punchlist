"""Once the view is ready, the objects alive are collected once and frozen, so a full collection of
the interpreter stalls no key.

The app is given a fake that counts its calls; the real freeze is run alone and undone."""

import asyncio
import gc
from collections.abc import Iterator

import pytest

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp, freeze_the_start

pytestmark = pytest.mark.view


def _task(id: str, position: str) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store((StoredList(TaskList("l1", "Trips", ""), (_task("a", "1"), _task("b", "2"))),))


def _calls_after(*keys: str) -> int:
    """How often the app called what it is given for ready, after the keys."""
    calls: list[None] = []

    async def drive() -> None:
        app = ViewApp(
            _STORE,
            Sync.LOCAL_ONLY,
            lambda store: None,
            lambda: "new",
            at_ready=lambda: calls.append(None),
        )
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()

    asyncio.run(drive())
    return len(calls)


class TestTheViewThatIsReady:
    def test_it_calls_what_it_is_given_once(self) -> None:
        assert _calls_after() == 1

    def test_keys_and_the_panel_of_keys_call_it_no_more(self) -> None:
        assert _calls_after("l", "j", "question_mark", "escape", "k") == 1


class TestTheFreezeOfTheStart:
    @pytest.fixture
    def frozen(self) -> Iterator[int]:
        gc.unfreeze()
        freeze_the_start()
        yield gc.get_freeze_count()
        gc.unfreeze()

    def test_it_leaves_the_objects_alive_frozen(self, frozen: int) -> None:
        assert frozen > 0
