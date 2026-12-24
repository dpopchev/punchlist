"""The Textual shell of the view -- the thin app that draws the columns of the pure view."""

from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.widgets import Static

from punchlist.store import Store
from punchlist.sync import Sync, sync_line
from punchlist.view import (
    Column,
    View,
    column_lines,
    moved_down_view,
    moved_left_view,
    moved_right_view,
    moved_up_view,
)


def _text(view: View, store: Store, column: Column) -> str:
    """The lines of one column joined by a line break."""
    return "\n".join(column_lines(view, store, column))


def _classes(view: View, column: Column) -> str:
    """The style classes of one column: `focused` besides `column` for the one with the focus."""
    return "column focused" if column is view.focus else "column"


class ViewApp(App[None]):
    """The task lists, the tasks of the selected task list and the detail of the selected task.

    The three columns are always on the screen, side by side. j and k move inside the focused
    column, l and Enter move the focus to the right and h to the left, q leaves.
    Under them one line says which sync is set up.
    """

    CSS = """
    .column { width: 1fr; height: 100%; padding: 0 1; border: round $panel; }
    #tasks, #detail { width: 2fr; }
    .column.focused { border: round $accent; }
    #sync { height: 1; padding: 0 1; }
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("j", "down", "Down"),
        Binding("k", "up", "Up"),
        Binding("h", "left", "Left"),
        Binding("l", "right", "Right"),
        Binding("enter", "right", "Right", show=False),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store, sync: Sync) -> None:
        super().__init__()
        self._store = store
        self._sync = sync
        self._view = View()

    def compose(self) -> ComposeResult:
        """Yield the three columns, each a Static; markup is off to keep square brackets."""
        with Horizontal():
            for column in Column:
                yield Static(
                    _text(self._view, self._store, column),
                    id=column.value,
                    classes=_classes(self._view, column),
                    markup=False,
                )
        yield Static(sync_line(self._sync), id="sync", markup=False)

    def _move(self, view: View) -> None:
        """Keep the view and draw its columns: their lines, and `focused` on the one in focus."""
        self._view = view
        for column in Column:
            widget = self.query_one(f"#{column.value}", Static)
            widget.update(_text(view, self._store, column))
            widget.set_class(column is view.focus, "focused")

    def action_down(self) -> None:
        """Move the selection of the focused column down, or scroll the detail."""
        self._move(moved_down_view(self._view, self._store))

    def action_up(self) -> None:
        """Move the selection of the focused column up, or scroll the detail back."""
        self._move(moved_up_view(self._view, self._store))

    def action_right(self) -> None:
        """Move the focus one column to the right."""
        self._move(moved_right_view(self._view, self._store))

    def action_left(self) -> None:
        """Move the focus one column to the left."""
        self._move(moved_left_view(self._view, self._store))


def show_view(store: Store, sync: Sync) -> None:
    """Run the app over the store and the sync set up until the user leaves it."""
    ViewApp(store, sync).run()
