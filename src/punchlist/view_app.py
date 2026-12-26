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
    column_rows,
    focused_row,
    frame_titles,
    move_selected_down,
    move_selected_up,
    moved_down_view,
    moved_left_view,
    moved_right_view,
    moved_up_view,
    selected_row,
    shown_window,
    toggle_selected_task,
    unsaved_line,
)

# The rows a column draws at a width in cells.
RowsAt = Callable[[int], list[str]]


class ColumnText(Static):
    """One column: a window over its rows at the size it has, one row highlighted or none.

    The rows are asked for at the width the column has at each paint; markup is off, so square
    brackets stay whole. Given a selected row, the column shows as many rows as its height holds,
    moved only when the selected row would leave them; given none, it shows every row from the top.
    """

    def __init__(
        self,
        rows_at: RowsAt,
        row: int | None,
        *,
        selected: int | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        super().__init__(markup=False, id=id, classes=classes)
        self._rows_at = rows_at
        self._row = row
        self._selected = selected
        self._top = 0

    def show(self, rows_at: RowsAt, row: int | None, *, selected: int | None = None) -> None:
        """Draw the rows of `rows_at`, the row at that index highlighted, at the next paint.

        The window moves at once to the selected row, so a key pressed after another is read
        against the window the first one left.
        """
        self._rows_at = rows_at
        self._row = row
        self._selected = selected
        self._shown()
        self.refresh()

    def _shown(self) -> tuple[int, list[str]]:
        """The first row shown and the rows shown, the top kept for the next call.

        The width and the height are known only once the column is laid out, so they are read
        here; before then no height is known and the top stays. With no selected row every row is
        shown from the top.
        """
        rows = self._rows_at(self.content_size.width)
        if self._selected is None:
            return 0, rows
        window = shown_window(rows, self._selected, self.content_size.height, self._top)
        self._top = window.top
        return window.top, list(window.rows)

    def render(self) -> Content:
        """The rows shown at the size the column has when it is painted, the highlighted reversed.

        The size is asked at each paint, so a resize paints again and a smaller height brings the
        selected row back into the window.
        """
        first, rows = self._shown()
        content = Content("\n".join(rows))
        if self._row is None or not 0 <= self._row - first < len(rows):
            return content
        index = self._row - first
        start = sum(len(shown) + 1 for shown in rows[:index])
        return content.stylize("reverse", start, start + len(rows[index]))


def _rows_at(view: View, store: Store, column: Column) -> RowsAt:
    """The rows of one column of the view, by the width asked for."""
    return lambda width: column_rows(view, store, column, width)


def _highlighted(view: View, column: Column) -> int | None:
    """The row of the column to highlight: that of the focused column, none for the others."""
    return focused_row(view) if column is view.focus else None


def _classes(view: View, column: Column) -> str:
    """The style classes of one column: `focused` besides `column` for the one with the focus."""
    return "column focused" if column is view.focus else "column"


class ViewApp(App[None]):
    """The task lists, the tasks of the selected task list and the detail of the selected task.

    The three columns are always on the screen, side by side, in one frame: its top edge shows the
    title of the selected task list and its bottom edge that of the selected task, each whole
    where the edge is wide enough and cut with a mark where it is not. A row of the task lists or
    of the tasks too long for its column is one row cut with the same mark; the detail wraps. A
    column with more rows than its height shows a window over them, which moves only when the
    selected row would leave it, so the selected row of each column is always shown. The selected
    row of the focused column is drawn in reverse. j and k move inside the focused column, l and
    Enter move the focus to the right and h to the left, q leaves. J and K move the selected task
    list, with the focus on the task lists, or the selected task, with the focus on
    the tasks, one place down or up and save the order at once. x, with the focus on the tasks,
    marks the selected task done, or open again, and saves the change at once; with the focus
    elsewhere it does nothing. A save that fails leaves the order or the status as it was. Under
    the columns one line says which sync is set up, or that the change could not be saved.
    """

    CSS = """
    #frame {
        height: 1fr; border: round $panel;
        border-title-align: left; border-subtitle-align: left;
    }
    .column { width: 1fr; height: 100%; padding: 0 1; }
    #tasks, #detail { width: 2fr; border-left: solid $panel; }
    #sync { height: 1; padding: 0 1; }
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("j", "down", "Down"),
        Binding("k", "up", "Up"),
        Binding("J", "move_down", "Move down"),
        Binding("K", "move_up", "Move up"),
        Binding("x", "mark_done", "Done"),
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
        """Yield one frame around the three columns, its titles on its edges, and the sync line."""
        frame = Horizontal(id="frame")
        self._title(frame)
        with frame:
            for column in Column:
                yield ColumnText(
                    _rows_at(self._view, self._store, column),
                    _highlighted(self._view, column),
                    selected=selected_row(self._view, column),
                    id=column.value,
                    classes=_classes(self._view, column),
                )
        yield Static(sync_line(self._sync), id="sync", markup=False)

    def _title(self, frame: Horizontal) -> None:
        """Put the titles of the view on the edges of the frame, whole; the frame cuts them.

        A title is plain text, so square brackets stay whole, and an empty one leaves its edge bare.
        """
        edges = frame_titles(self._view, self._store)
        frame.border_title = Content(edges.top) if edges.top else None
        frame.border_subtitle = Content(edges.bottom) if edges.bottom else None

    def _move(self, view: View) -> None:
        """Keep the view and draw it: titles, rows, the highlight, and `focused` on the focus."""
        self._view = view
        self._title(self.query_one("#frame", Horizontal))
        for column in Column:
            widget = self.query_one(f"#{column.value}", ColumnText)
            widget.show(
                _rows_at(view, self._store, column),
                _highlighted(view, column),
                selected=selected_row(view, column),
            )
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

    def action_mark_done(self) -> None:
        """Mark the selected task done, or open again, saved at once; a no-op off the tasks."""
        self._arrange(toggle_selected_task)

    def action_right(self) -> None:
        """Move the focus one column to the right."""
        self._move(moved_right_view(self._view, self._store))

    def action_left(self) -> None:
        """Move the focus one column to the left."""
        self._move(moved_left_view(self._view, self._store))


def show_view(store: Store, sync: Sync, save: SaveStore) -> None:
    """Run the app over the store and the sync set up until the user leaves it.

    `save` is given the whole store each time the order of the task lists or of the tasks, or the
    status of a task, changes.
    """
    ViewApp(store, sync, save).run()
