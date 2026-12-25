"""The Textual shell of the view -- the thin app that draws the columns of the pure view."""

from collections.abc import Callable
from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.content import Content
from textual.widgets import Static

from punchlist.store import SaveStore, Store, StoreError
from punchlist.sync import Sync, sync_line
from punchlist.view import (
    Arrangement,
    Column,
    View,
    column_lines,
    move_selected_down,
    move_selected_up,
    moved_down_view,
    moved_left_view,
    moved_right_view,
    moved_up_view,
    unsaved_line,
)

# The rows a column draws at a width in cells.
RowsAt = Callable[[int], list[str]]


class ColumnText(Static):
    """One column: its rows drawn as the width it has takes them, one row highlighted or none.

    The rows are asked for at the width the column has at each paint; markup is off, so square
    brackets stay whole.
    """

    def __init__(
        self,
        rows_at: RowsAt,
        row: int | None,
        *,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        super().__init__(markup=False, id=id, classes=classes)
        self._rows_at = rows_at
        self._row = row

    def show(self, rows_at: RowsAt, row: int | None) -> None:
        """Draw the rows of `rows_at`, the row at that index highlighted, at the next paint."""
        self._rows_at = rows_at
        self._row = row
        self.refresh()

    def render(self) -> Content:
        """The rows at the width the column has when it is painted, the highlighted one reversed.

        The width is known only once the column is laid out, so the rows are asked for at each
        paint; a resize paints again.
        """
        rows = self._rows_at(self.content_size.width)
        content = Content("\n".join(rows))
        if self._row is None or self._row >= len(rows):
            return content
        start = sum(len(row) + 1 for row in rows[: self._row])
        return content.stylize("reverse", start, start + len(rows[self._row]))


def _text(view: View, store: Store, column: Column) -> str:
    """The lines of one column joined by a line break."""
    return "\n".join(column_lines(view, store, column))


def _classes(view: View, column: Column) -> str:
    """The style classes of one column: `focused` besides `column` for the one with the focus."""
    return "column focused" if column is view.focus else "column"


class ViewApp(App[None]):
    """The task lists, the tasks of the selected task list and the detail of the selected task.

    The three columns are always on the screen, side by side. j and k move inside the focused
    column, l and Enter move the focus to the right and h to the left, q leaves. J and K move the
    selected task list, with the focus on the task lists, or the selected task, with the focus on
    the tasks, one place down or up and save the order at once; a save that fails leaves the order
    as it was. Under the columns one line says which sync is set up, or that the order could not
    be saved.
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
        Binding("J", "move_down", "Move down"),
        Binding("K", "move_up", "Move up"),
        Binding("h", "left", "Left"),
        Binding("l", "right", "Right"),
        Binding("enter", "right", "Right", show=False),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store, sync: Sync, save: SaveStore) -> None:
        super().__init__()
        self._store = store
        self._sync = sync
        self._save = save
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

    def _arrange(self, move: Callable[[View, Store, SaveStore], Arrangement]) -> None:
        """Keep the arrangement the move gives and draw it; a save that fails is said in a line."""
        try:
            arranged = move(self._view, self._store, self._save)
        except (OSError, StoreError) as error:
            self.query_one("#sync", Static).update(unsaved_line(error))
            return
        self._store = arranged.store
        self._move(arranged.view)
        self.query_one("#sync", Static).update(sync_line(self._sync))

    def action_down(self) -> None:
        """Move the selection of the focused column down, or scroll the detail."""
        self._move(moved_down_view(self._view, self._store))

    def action_up(self) -> None:
        """Move the selection of the focused column up, or scroll the detail back."""
        self._move(moved_up_view(self._view, self._store))

    def action_move_down(self) -> None:
        """Move the selected task list or task one place down, saved at once."""
        self._arrange(move_selected_down)

    def action_move_up(self) -> None:
        """Move the selected task list or task one place up, saved at once."""
        self._arrange(move_selected_up)

    def action_right(self) -> None:
        """Move the focus one column to the right."""
        self._move(moved_right_view(self._view, self._store))

    def action_left(self) -> None:
        """Move the focus one column to the left."""
        self._move(moved_left_view(self._view, self._store))


def show_view(store: Store, sync: Sync, save: SaveStore) -> None:
    """Run the app over the store and the sync set up until the user leaves it.

    `save` is given the whole store each time the order of the task lists or of the tasks changes.
    """
    ViewApp(store, sync, save).run()
