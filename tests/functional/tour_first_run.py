"""The first run of punch through the view, shared by the functional tests of the tour steps.

The first run is run with no store file, through the overview with a fake per effect, and ViewApp
is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and what
the view draws is returned; never main(). The data is the demo the run writes, and the fake save
keeps what it is given.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from textual.geometry import Region
from textual.widgets import Static

from punchlist.overview import run as run_overview
from punchlist.store import Store, load_store, store_to_text
from punchlist.sync import Sync
from punchlist.view_app import ViewApp

_STORE_PATH = Path("/fake/data/store.json")


@dataclass(frozen=True)
class Drawn:
    """What one run of punch drew: the tasks, and the rows each column paints."""

    tasks: str
    lists_rows: list[str]
    tasks_rows: list[str]
    detail_rows: list[str]


def _painted(widget: Static) -> list[str]:
    """Every row the column paints inside its padding, the blank ones kept."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    start = 1 + bool(widget.styles.border_left[0])
    return [strip.text[start:-1].rstrip() for strip in strips]


def first_runs(keys: Sequence[str], runs: int = 1) -> list[Drawn]:
    """Run punch with no store file, then again on the store it wrote until `runs` runs are made;
    press the keys in the view of each and return what each drew."""
    files: dict[Path, str] = {}
    drawn: list[Drawn] = []

    def read_text(path: Path) -> str:
        if path not in files:
            raise FileNotFoundError(path)
        return files[path]

    def save(store: Store) -> None:
        files[_STORE_PATH] = store_to_text(store)

    def show(store: Store, sync: Sync) -> None:
        async def drive() -> None:
            app = ViewApp(store, sync, save, lambda: "new")
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await pilot.press(*keys)
                await pilot.pause()
                drawn.append(
                    Drawn(
                        str(app.query_one("#tasks", Static).render()),
                        _painted(app.query_one("#lists", Static)),
                        _painted(app.query_one("#tasks", Static)),
                        _painted(app.query_one("#detail", Static)),
                    )
                )

        asyncio.run(drive())

    for _ in range(runs):
        run_overview(
            lambda: load_store(_STORE_PATH, read_text=read_text),
            store_exists=lambda: _STORE_PATH in files,
            save=save,
            token_is_stored=lambda: False,
            show=show,
            out=lambda line: None,
        )
    return drawn


def first_run_tasks(keys: Sequence[str]) -> str:
    """Run punch with no store file, press the keys in the view and return the tasks it drew."""
    return first_runs(keys)[0].tasks
