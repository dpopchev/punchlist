"""The Textual shell of the overview -- the thin app bound to the pure functions of overview."""

from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.widgets import Static

from punchlist.outline import outline_of, outline_tasks
from punchlist.outline_screen import OutlineScreen
from punchlist.overview import Overview, overview_lines, overview_of, select_next, select_previous
from punchlist.store import Store


def _text(overview: Overview) -> str:
    """The lines of the overview joined by a line break."""
    return "\n".join(overview_lines(overview))


class OverviewApp(App[None]):
    """The full-screen list of the task list titles of a store.

    j and k move, Enter opens the tasks of the selected task list, q leaves.
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("j", "next", "Next"),
        Binding("k", "previous", "Previous"),
        Binding("enter", "open", "Open"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store) -> None:
        super().__init__()
        self._store = store
        self._overview = overview_of(store)

    def compose(self) -> ComposeResult:
        """Yield the one Static that holds the lines; its markup is off to keep square brackets."""
        yield Static(_text(self._overview), id="lists", markup=False)

    def _move(self, overview: Overview) -> None:
        """Keep the overview and show its lines."""
        self._overview = overview
        self.query_one("#lists", Static).update(_text(overview))

    def action_next(self) -> None:
        """Select the next title."""
        self._move(select_next(self._overview))

    def action_previous(self) -> None:
        """Select the previous title."""
        self._move(select_previous(self._overview))

    def action_open(self) -> None:
        """Push the outline of the tasks of the selected task list; nothing when none is there."""
        if not self._overview.titles:
            return
        stored = self._store.lists[self._overview.selected]
        self.push_screen(OutlineScreen(outline_of(stored.tasks), outline_tasks(stored.tasks)))


def show_overview(store: Store) -> None:
    """Run the app over the store until the user leaves it."""
    OverviewApp(store).run()
