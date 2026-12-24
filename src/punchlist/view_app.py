"""The Textual shell of the view -- the thin app that draws the columns of the pure view."""

from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.widgets import Static

from punchlist.store import Store
from punchlist.view import Column, View, column_lines


def _text(view: View, store: Store, column: Column) -> str:
    """The lines of one column joined by a line break."""
    return "\n".join(column_lines(view, store, column))


def _classes(view: View, column: Column) -> str:
    """The style classes of one column: `focused` besides `column` for the one with the focus."""
    return "column focused" if column is view.focus else "column"


class ViewApp(App[None]):
    """The task lists, the tasks of the selected task list and the detail of the selected task.

    The three columns are always on the screen, side by side; q leaves.
    """

    CSS = """
    .column { width: 1fr; height: 100%; padding: 0 1; border: round $panel; }
    #tasks, #detail { width: 2fr; }
    .column.focused { border: round $accent; }
    """

    BINDINGS: ClassVar[list[BindingType]] = [Binding("q", "quit", "Quit")]

    def __init__(self, store: Store) -> None:
        super().__init__()
        self._store = store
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


def show_view(store: Store) -> None:
    """Run the app over the store until the user leaves it."""
    ViewApp(store).run()
