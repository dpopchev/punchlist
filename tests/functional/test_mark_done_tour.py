"""The criterion of S-0032: the demo holds a step that names x, and pressing x on it marks it done.

The first run of punch is run with no store file, through the overview with a fake per effect, and
ViewApp is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and
the tasks the view draws are read; never main(). The data is the demo the run writes, and the fake
save keeps what it is given. Until the demo holds the step the criterion does not hold, so the test
carries the strict xfail mark _NOT_YET, which the Task that makes the step removes.
"""

import asyncio
from collections.abc import Sequence
from pathlib import Path

import pytest
from textual.widgets import Static

from punchlist.overview import run as run_overview
from punchlist.store import Store, load_store, store_to_text
from punchlist.sync import Sync
from punchlist.view_app import ViewApp

_STORE_PATH = Path("/fake/data/store.json")
_NOT_YET = pytest.mark.xfail(strict=True, reason="the demo holds no step that names x yet")

pytestmark = [pytest.mark.functional, _NOT_YET]


def _first_run_tasks(keys: Sequence[str]) -> str:
    """Run punch with no store file, press the keys in the view and return the tasks it drew."""
    files: dict[Path, str] = {}
    drawn: dict[str, str] = {}

    def read_text(path: Path) -> str:
        if path not in files:
            raise FileNotFoundError(path)
        return files[path]

    def save(store: Store) -> None:
        files[_STORE_PATH] = store_to_text(store)

    def show(store: Store, sync: Sync) -> None:
        async def drive() -> None:
            app = ViewApp(store, sync, save, lambda: "new")
            async with app.run_test() as pilot:
                await pilot.pause()
                await pilot.press(*keys)
                await pilot.pause()
                drawn["tasks"] = str(app.query_one("#tasks", Static).render())

        asyncio.run(drive())

    run_overview(
        lambda: load_store(_STORE_PATH, read_text=read_text),
        store_exists=lambda: _STORE_PATH in files,
        save=save,
        token_is_stored=lambda: False,
        show=show,
        out=lambda line: None,
    )
    return drawn["tasks"]


def test_pressing_x_on_the_step_that_names_x_marks_it_done() -> None:
    # Start here, then Arrange and Full task with j, the focus to the tasks with l, then the step
    # that names x, the third row of Full task, selected with j and j.
    tasks = _first_run_tasks(["j", "j", "l", "j", "j", "x"]).splitlines()
    assert "  [x] Press x: mark done" in tasks
