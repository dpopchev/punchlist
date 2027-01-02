"""The Textual shell of the view -- the thin app that draws the columns of the pure view."""

import gc
import threading
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import dataclass, replace
from functools import partial
from typing import ClassVar, assert_never

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.content import Content
from textual.geometry import Size
from textual.message import Message
from textual.screen import ModalScreen, Screen
from textual.widgets import Input, Static

from punchlist.after_done import AfterDone
from punchlist.conflict_panel import (
    PANEL_KEYS,
    ConflictPanel,
    chosen_version,
    conflict_panel_of,
    moved_down_panel,
    moved_up_panel,
    panel_after_choice,
    panel_rows,
    panel_title,
    waiting_line,
)
from punchlist.detail import DetailField
from punchlist.editor import EditorError, EditText, no_editor
from punchlist.keys import key_help_lines
from punchlist.reading import LoadReading, no_reading, waiting_conflicts
from punchlist.side import Side
from punchlist.store import SaveStore, Store, StoreError, local_changes
from punchlist.sync import (
    AskPush,
    PushQuestion,
    RunPush,
    RunSync,
    Sync,
    Synced,
    no_push,
    no_push_question,
    no_sync,
    question_keys,
    sending_line,
    sync_line,
    unpulled_line,
    unpushed_line,
)
from punchlist.view import (
    TITLE_LIMIT,
    Arrangement,
    Column,
    DueError,
    LinkToOpen,
    NewId,
    Past,
    Scroll,
    View,
    added_list,
    added_task,
    asked_line,
    clamped_top,
    column_rows,
    cut_row,
    deleted_list,
    deleted_task,
    deletes_list,
    deletes_task,
    due_from_typed,
    edited_due,
    edited_notes,
    edited_title,
    enter_edits,
    field_to_edit,
    focused_row,
    followed_view,
    frame_titles,
    indent_selected_task,
    link_to_open,
    list_deletion_question,
    move_selected_down,
    move_selected_up,
    moved_down_view,
    moved_left_view,
    moved_right_view,
    moved_up_view,
    opened_line,
    opens_list_title_row,
    opens_title_row,
    outdent_selected_task,
    pushed_view,
    recorded_change,
    scrolled_view,
    selected_row,
    shown_window,
    toggle_selected_task,
    undone_change,
    unopened_line,
    unsaved_line,
    window_row_at,
    without_last_change,
)

# The rows a column draws at a width in cells.
RowsAt = Callable[[int], list[str]]

# The index of the row a column has selected among the rows it draws at a width in cells.
RowAt = Callable[[int], int]


class ColumnText(Static):
    """One column: a window over its rows at the size it has, one row highlighted or none.

    The rows are asked for at the width the column has at each paint; markup is off, so square
    brackets stay whole. Given a selected row, the column shows as many rows as its height holds,
    moved only when the selected row would leave them; given none, it shows every row from the top.
    Given `selected_at`, the selected row is asked for at the width of each paint in place of
    `selected`, and a highlighted row, when there is one, is that row: the rows of the detail
    wrap, so the row of its selected field depends on the width. Given a `top`, the window starts
    at that row, kept inside the rows, whatever row is selected, until it is given none again.
    """

    def __init__(
        self,
        rows_at: RowsAt,
        row: int | None,
        *,
        selected: int | None = None,
        selected_at: RowAt | None = None,
        top: int | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        super().__init__(markup=False, id=id, classes=classes)
        self._rows_at = rows_at
        self._row = row
        self._selected = selected
        self._selected_at = selected_at
        self._set_top = top
        self._top = 0
        self._built: tuple[RowsAt, int, list[str]] | None = None

    def _rows(self, width: int) -> list[str]:
        """The rows at the width, asked for once for each `rows_at` given and each width.

        `rows_at` draws from the view and the store it was made of, which never change, so the
        rows of the same one at the same width are the same.
        """
        if self._built is None or self._built[:2] != (self._rows_at, width):
            self._built = (self._rows_at, width, self._rows_at(width))
        return self._built[2]

    @property
    def top(self) -> int:
        """The index of the first row shown at the last paint or draw."""
        return self._top

    def show(
        self,
        rows_at: RowsAt,
        row: int | None,
        *,
        selected: int | None = None,
        selected_at: RowAt | None = None,
        top: int | None = None,
    ) -> None:
        """Draw the rows of `rows_at`, the row at that index highlighted, at the next paint.

        The window moves at once to the selected row, or to the `top` given, so a key pressed
        after another is read against the window the first one left.
        """
        self._rows_at = rows_at
        self._row = row
        self._selected = selected
        self._selected_at = selected_at
        self._set_top = top
        self._shown()
        self.refresh()

    def _shown(self) -> tuple[int, list[str], int | None]:
        """The first row shown, the rows shown and the row highlighted; the top is kept.

        The width and the height are known only once the column is laid out, so they are read
        here; before then no height is known and the top stays. With no selected row every row is
        shown from the top.
        """
        width = self.content_size.width
        rows = self._rows(width)
        selected = self._selected if self._selected_at is None else self._selected_at(width)
        row = self._row if self._selected_at is None or self._row is None else selected
        if selected is None:
            return 0, rows, row
        if self._set_top is not None:
            height = self.content_size.height
            self._top = clamped_top(len(rows), height, self._set_top)
            return self._top, rows[self._top : self._top + max(height, 0)], row
        window = shown_window(rows, selected, self.content_size.height, self._top)
        self._top = window.top
        return window.top, list(window.rows), row

    def render(self) -> Content:
        """The rows shown at the size the column has when it is painted, the highlighted reversed.

        The size is asked at each paint, so a resize paints again and a smaller height brings the
        selected row back into the window.
        """
        first, rows, row = self._shown()
        content = Content("\n".join(rows))
        if row is None or not 0 <= row - first < len(rows):
            return content
        index = row - first
        start = sum(len(shown) + 1 for shown in rows[:index])
        return content.stylize("reverse", start, start + len(rows[index]))


class SyncLine(Static):
    """The line under the columns, cut to the width of the row at each paint with the mark of a cut.

    The row is one row high, so a text longer than its width would wrap and its second row be
    clipped with no mark. The cut is the one a title too long for its column takes (`cut_row`),
    asked at the width the row has when it is painted; before the first layout no width is known
    and the text is kept whole.
    """

    def render(self) -> Content:
        """The text of the line, cut to the width of the row."""
        text = str(super().render())
        width = self.content_size.width
        return Content(text if width <= 0 else cut_row(text, width))


# What the row of the title says while it is empty.
_TITLE_HINT = "Title of the new task: Enter saves, Esc cancels"

# What the row of the title says while it is empty, for a task list.
_LIST_HINT = "Title of the new task list: Enter saves, Esc cancels"

# What the row says while it is emptied on the way to another title.
_EDIT_HINT = "Title: Enter saves, Esc cancels"

# What the row of a due date says while it is empty.
_DUE_HINT = "Due date as YYYY-MM-DD, empty for none: Enter saves, Esc cancels"


class TitleRow(Input):
    """The row at the bottom that takes a title, shown only while it is typed.

    It takes the title of a new task, empty at first, or the title to edit, held at first with the
    cursor at its end.

    It is disabled and not shown otherwise, so it never holds the focus. While it is open it takes
    the keys that type a letter, so the keys of the view move nothing, and Enter and Esc too, all
    in the order they come, so a title and its Enter sent at once are read in that order. Both
    close it; Enter then says the text.
    """

    class Typed(Message):
        """The text typed when Enter was pressed on the row, which has closed by then."""

        def __init__(self, text: str) -> None:
            super().__init__()
            self.text = text

    def __init__(self) -> None:
        super().__init__(
            id="title",
            max_length=TITLE_LIMIT,
            placeholder=_TITLE_HINT,
            select_on_focus=False,
            disabled=True,
        )

    @property
    def is_open(self) -> bool:
        """Whether the row is shown and takes the keys."""
        return self.display

    def open(self, title: str = "", hint: str = _TITLE_HINT) -> None:
        """Show the row holding `title` and give it the focus at once, the next key types in it.

        The cursor stands at the end of the title, and nothing of it is selected.
        """
        self.placeholder = hint
        self.value = title
        self.cursor_position = len(title)
        self.disabled = False
        self.display = True
        self.app.set_focus(self)

    def close(self) -> None:
        """Hide the row, drop what was typed and give the keys back to the view."""
        self.display = False
        self.disabled = True
        self.value = ""
        self.app.set_focus(None)

    def _on_paste(self, event: events.Paste) -> None:
        """Insert the first line of a paste cut to the room the title has left, at the cursor.

        Input refuses a paste that would pass its limit whole, so the text is cut here first: the
        selection, if any, gives up its room, and a paste within the limit is taken whole as before.
        Given to this handler alone, the paste does not reach the handler of Input.
        """
        event.stop()
        event.prevent_default()
        lines = event.text.splitlines()
        if not lines:
            return
        start, end = sorted(self.selection)
        room = TITLE_LIMIT - (len(self.value) - (end - start))
        text = lines[0][: max(room, 0)]
        if text:
            self.replace(text, start, end)

    async def on_key(self, event: events.Key) -> None:
        """Close the row on Enter, saying the text typed, and on Esc, saying nothing."""
        if event.key not in ("enter", "escape") or not self.is_open:
            return
        event.stop()
        event.prevent_default()
        typed = self.value
        self.close()
        if event.key == "enter":
            self.post_message(self.Typed(typed))


class KeysScreen(ModalScreen[None]):
    """The panel of the keys of the view: one screen over the view, closed by ?, Esc or q.

    It stands in front of the view, as the panel of the conflicts does, one of the two at a time.
    The keys of the view, all but q, are priority bindings of the app: they are looked up before
    those of the panel, and the check of the actions refuses them while the panel is on top, so they
    touch nothing behind it. The keys of the panel act, j and k scrolling it. The list is drawn
    whole in a box that scrolls, never taking the focus, so no other key moves it.
    """

    CSS = """
    KeysScreen { align: center middle; background: $background; }
    #keys-scroll {
        width: 76; max-width: 100%; height: auto; max-height: 100%;
        border: round $panel; padding: 0 1; background: $surface;
    }
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("question_mark", "close", "Close", show=False),
        Binding("escape", "close", "Close", show=False),
        Binding("q", "close", "Close", show=False),
        Binding("j", "scroll_list(1)", "Down", show=False),
        Binding("k", "scroll_list(-1)", "Up", show=False),
    ]

    def compose(self) -> ComposeResult:
        """Yield the box that scrolls, holding the lines of the list of keys."""
        scroll = VerticalScroll(id="keys-scroll", can_focus=False)
        scroll.border_title = "Keys"
        with scroll:
            yield Static("\n".join(key_help_lines()), id="keys", markup=False)

    def action_close(self) -> None:
        """Close the panel and give the view back as it was."""
        self.dismiss()

    def action_scroll_list(self, rows: int) -> None:
        """Scroll the list by that many rows, down for a positive number, stopping at its ends."""
        self.query_one("#keys-scroll", VerticalScroll).scroll_relative(y=rows, animate=False)


class ConflictText(Static):
    """The conflict the panel shows, as many rows high as it takes at the width it has."""

    def __init__(self, panel: ConflictPanel) -> None:
        super().__init__(id="conflict", markup=False)
        self._panel = panel

    @property
    def panel(self) -> ConflictPanel:
        """The panel as it stands, with the conflict shown."""
        return self._panel

    def show(self, panel: ConflictPanel) -> None:
        """Draw the conflict the panel has selected, at the next paint."""
        self._panel = panel
        self.refresh(layout=True)

    def get_content_height(self, container: Size, viewport: Size, width: int) -> int:
        """The count of the rows the conflict takes at the width."""
        return len(panel_rows(self._panel, width))

    def render(self) -> Content:
        """The rows of the conflict at the width the text has when it is painted."""
        return Content("\n".join(panel_rows(self._panel, self.content_size.width)))


# Chooses the version of a side for the conflict a panel shows, saved at once, and gives the panel
# after it, None where it closes: with no conflict left, or a choice that could not be saved.
Choose = Callable[[ConflictPanel, Side], ConflictPanel | None]

# Takes back the last choice made in a panel, saved at once, and gives the panel after it, None
# where it closes since that could not be saved; the panel as it is with no choice to take back.
TakeBack = Callable[[ConflictPanel], ConflictPanel | None]


class ConflictsScreen(ModalScreen[None]):
    """The panel of the conflicts that wait: one screen over the view, closed by c, Esc or q.

    It shows one conflict at a time, the version of this machine above the version of Google; j and
    k show the next and the one before, and Ctrl+d and Ctrl+u scroll one that is higher than the
    terminal. m keeps the version of this machine for the conflict shown and t takes the version of
    Google, through the callable `choose`; the next one is then shown, and after the last the panel
    closes. u takes back the last choice made since the panel was opened, through `take_back`. A
    choice, or one taken back, that cannot be saved closes the panel, so the line under the columns
    that says so is seen. The keys of the view are kept from acting behind it as behind the panel
    of the keys.
    """

    CSS = """
    ConflictsScreen { align: center middle; background: $background; }
    #conflict-scroll {
        width: 100; max-width: 100%; height: auto; max-height: 100%;
        border: round $panel; padding: 0 1; background: $surface;
        border-subtitle-align: left;
    }
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("c", "close", "Close", show=False),
        Binding("escape", "close", "Close", show=False),
        Binding("q", "close", "Close", show=False),
        Binding("j", "next", "Next", show=False),
        Binding("k", "previous", "Previous", show=False),
        Binding("m", "keep_mine", "Keep mine", show=False),
        Binding("t", "take_theirs", "Take theirs", show=False),
        Binding("u", "take_back", "Undo", show=False),
        Binding("ctrl+d", "scroll_half(1)", "Half down", show=False),
        Binding("ctrl+u", "scroll_half(-1)", "Half up", show=False),
    ]

    def __init__(self, panel: ConflictPanel, choose: Choose, take_back: TakeBack) -> None:
        super().__init__()
        self._first = panel
        self._choose = choose
        self._take_back = take_back

    def compose(self) -> ComposeResult:
        """Yield the box that scrolls, holding the first conflict, its count on the top edge and
        the keys on the bottom one."""
        scroll = VerticalScroll(id="conflict-scroll", can_focus=False)
        scroll.border_title = panel_title(self._first)
        scroll.border_subtitle = PANEL_KEYS
        with scroll:
            yield ConflictText(self._first)

    def _show(self, change: Callable[[ConflictPanel], ConflictPanel | None]) -> None:
        """Show the conflict of the panel the change gives, from its first row; close the panel
        where it gives none."""
        text = self.query_one(ConflictText)
        panel = change(text.panel)
        if panel is None:
            self.dismiss()
            return
        text.show(panel)
        scroll = self.query_one("#conflict-scroll", VerticalScroll)
        scroll.border_title = panel_title(panel)
        scroll.scroll_home(animate=False)

    def action_keep_mine(self) -> None:
        """Keep the version of this machine for the conflict shown, saved at once."""
        self._show(lambda panel: self._choose(panel, Side.HERE))

    def action_take_theirs(self) -> None:
        """Take the version of Google for the conflict shown, saved at once."""
        self._show(lambda panel: self._choose(panel, Side.GOOGLE))

    def action_take_back(self) -> None:
        """Take back the last choice made in this panel, saved at once; with none, do nothing."""
        self._show(self._take_back)

    def action_next(self) -> None:
        """Show the next conflict; the last stays."""
        self._show(moved_down_panel)

    def action_previous(self) -> None:
        """Show the conflict before; the first stays."""
        self._show(moved_up_panel)

    def action_scroll_half(self, way: int) -> None:
        """Scroll the conflict by half the height of the panel, down for 1 and up for -1."""
        scroll = self.query_one("#conflict-scroll", VerticalScroll)
        rows = max(scroll.content_size.height // 2, 1)
        scroll.scroll_relative(y=way * rows, animate=False)

    def action_close(self) -> None:
        """Close the panel and give the view back as it was."""
        self.dismiss()


class PushScreen(ModalScreen[bool]):
    """The question of a push: one screen over the view that lists the changes and gives True for
    y, once it was drawn, and False for any other key, which closes it and sends nothing.

    j and k scroll the list by one row, Ctrl+d and Ctrl+u by half its height, and leave the
    question open whether the list fits or not. A y typed before the changes were drawn is used up
    and agrees to nothing, so a push is never agreed to unseen. The first answer closes the
    question, and a key that comes before it is gone does nothing.
    """

    CSS = """
    PushScreen { align: center middle; background: $background; }
    #push-scroll {
        width: 76; max-width: 100%; height: auto; max-height: 100%;
        border: round $panel; padding: 0 1; background: $surface;
        border-subtitle-align: left;
    }
    """

    def __init__(self, question: PushQuestion) -> None:
        super().__init__()
        self._question = question
        self._is_drawn = False
        self._is_answered = False

    def compose(self) -> ComposeResult:
        """Yield the box that scrolls, holding one line for each change."""
        scroll = VerticalScroll(id="push-scroll", can_focus=False)
        scroll.border_title = "Push to Google"
        with scroll:
            yield Static("\n".join(self._question.lines), id="push", markup=False)

    def on_resize(self) -> None:
        """Once the list is drawn at the size of the terminal, name the keys under it."""
        self.call_after_refresh(self._name_keys)

    def _name_keys(self) -> None:
        """Name the keys on the bottom edge, those that scroll where the list is longer than its
        box, and take a y from now on: the edge names it only once it acts."""
        scroll = self.query_one("#push-scroll", VerticalScroll)
        scroll.border_subtitle = question_keys(self._question, scrolls=scroll.max_scroll_y > 0)
        self._is_drawn = True

    def on_key(self, event: events.Key) -> None:
        """Scroll the list, or answer the question, whatever the key."""
        event.stop()
        event.prevent_default()
        scroll = self.query_one("#push-scroll", VerticalScroll)
        half = max(scroll.content_size.height // 2, 1)
        rows = {"j": 1, "k": -1, "ctrl+d": half, "ctrl+u": -half}.get(event.key)
        if rows is not None:
            scroll.scroll_relative(y=rows, animate=False, immediate=True)
            return
        if self._is_answered or (event.key == "y" and not self._is_drawn):
            return
        self._is_answered = True
        self.dismiss(event.key == "y")


# The actions of the keys of the view, which act only while the row of the title is closed.
_VIEW_ACTIONS = frozenset(
    {"down", "up", "move_down", "move_up", "mark_done", "add_below", "add_above", "help"}
    | {"edit", "enter", "delete", "undo", "left", "right", "quit", "indent", "outdent"}
    | {"scroll_half_down", "scroll_half_up", "scroll_row_down", "scroll_row_up", "conflicts"}
    | {"goto"}
)


def _priority_actions(bindings: list[BindingType]) -> frozenset[str]:
    """The actions bound with priority in the bindings given."""
    return frozenset(b.action for b in bindings if isinstance(b, Binding) and b.priority)


def _rows_at(view: View, store: Store, column: Column) -> RowsAt:
    """The rows of one column of the view, by the width asked for."""
    return lambda width: column_rows(view, store, column, width)


def _selected_at(view: View, store: Store, column: Column) -> RowAt:
    """The row one column of the view has its window follow, by the width it draws at."""
    return lambda width: window_row_at(view, store, column, width)


def _top_set(view: View, column: Column) -> int | None:
    """The first row a scroll key set for one column: the detail alone has one, and only until
    another key is pressed."""
    return view.detail_top if column is Column.DETAIL else None


def _highlighted(view: View, column: Column) -> int | None:
    """The row of the column to highlight: that of the focused column, none for the others."""
    return focused_row(view) if column is view.focus else None


def _classes(view: View, column: Column) -> str:
    """The style classes of one column: `focused` besides `column` for the one with the focus."""
    return "column focused" if column is view.focus else "column"


RefusalOfEditor = Callable[[], str | None]


def no_refusal() -> str | None:
    """The question asked where none is put: no line refuses the editor, so it is run."""
    return None


# Hands a web address to the browser of the system; whether it was handed over.
OpenLink = Callable[[str], bool]


def no_browser(address: str) -> bool:
    """The opener where none is given: the address is handed to no browser."""
    return False


# The keys of a count typed before g then x or g then y.
_DIGITS = frozenset("0123456789")

# The count keeps no more than its last three digits, far past the links a task holds.
_COUNT_LIMIT = 1000


# The keys that change the store, or open what does, as Textual names them; Enter is one where it
# edits. While a pull or a push waits for Google they do nothing but say so.
_CHANGING_KEYS = frozenset(
    {"x", "J", "K", "o", "O", "i", "d", "u", "c", "greater_than_sign", "less_than_sign"}
)

# The line under the columns while a pull waits for Google.
_PULLING_LINE = "Google is being read: moving goes on, no change is taken until it answers."

# The line under the columns after a key that changes something while Google answers.
_NOT_DONE_LINE = "Not done: Google is being read. Press the key again once the pull has ended."

# The line under the columns after a key that changes something while changes are sent.
_NOT_DONE_SENDING_LINE = (
    "Not done: changes are being sent. Press the key again once the push has ended."
)

# The line under the columns after q while changes are sent.
_LEAVING_LINE = "Leaving once the changes are sent; a push that stops is said here instead."


@dataclass(frozen=True)
class _UnderWay:
    """A sync that waits for Google: the line that says so, the line of a key not done meanwhile,
    the message that brings its end, the line of an error it has none for, and whether q waits for
    its end, as it does for a push, which is never cut in the middle."""

    line: str
    not_done: str
    ended: Callable[[Synced], Message]
    failed: Callable[[object], str]
    holds_q: bool


# Does what is to be done once the first frame of the view is shown.
AtReady = Callable[[], None]


def nothing_at_ready() -> None:
    """What is done once the view is ready where nothing is asked for: nothing."""


def freeze_the_start() -> None:
    """Collect the objects alive once, then freeze them, so no later full collection reads them.

    A full collection of the interpreter reads every object alive, the modules of the start too,
    which stalls a key; the frozen ones are left out of each collection after this one.
    """
    gc.collect()
    gc.freeze()


class ViewApp(App[None]):
    """The task lists, the tasks of the selected task list and the detail of the selected task.

    The three columns are always on the screen, side by side, in one frame: its top edge shows the
    title of the selected task list and its bottom edge that of the selected task, each whole where
    the edge is wide enough and cut with a mark where it is not. A row of the task lists or of the
    tasks too long for its column is one row cut with the same mark; the detail wraps. A column with
    more rows than its height shows a window over them, which moves only when the selected row would
    leave it, so the selected row of each column is always shown. The selected row of the focused
    column is drawn in reverse; in the detail it is the first row of the selected field, the title,
    the notes or the due date, which the detail shows for every task. j and k move inside the
    focused column, from field to field in the detail; with the focus on a detail whose rows do not
    all fit its column, Ctrl+d and Ctrl+u scroll its rows by half the column, down and up, and
    Ctrl+e and Ctrl+y by one row, until another key is pressed, and a scroll that takes every row of
    the field selected out of the column selects the field of the row now first, or last, shown;
    with the focus elsewhere, or a detail that fits, they move nothing; l moves the focus to the
    right and h to the left, and Enter moves it to the right but in the detail, where it edits as i
    does; q leaves. J and K move the selected task list, with the focus on the task lists, or the
    selected task, with the focus on the tasks, one place down or up among the tasks of its own
    group, the open ones or the completed ones, which the column draws below the open ones, and
    save the order at once. x, with the focus on the tasks, marks the selected task done, or open
    again, and saves the change at once: a task marked done goes down among the completed ones and
    one opened again back among the open ones, at the place its position gives, and the selection
    stays on the row, or goes with the task, as `after_done` says; with the focus elsewhere x does
    nothing.
    o and O, with the focus on the tasks, open a row at the bottom
    for the title of a new task below or above the selected one: the keys type their letters there
    and move nothing, Enter saves the task at once and selects it, and Esc, or Enter on a title that
    is empty or only spaces, closes the row and adds nothing. With the focus on the task lists o and
    O open the same row for the title of a task list added below or above the selected one, which
    Enter saves at once and selects, with no task, the first one in a store with none. i opens the
    same row holding the title of the selected task, with the focus on the tasks or on the title of
    the detail, or of the
    selected task list, with the focus on the task lists, the cursor at its end: Enter saves the new
    title at once, shown everywhere the view shows it, and Esc, Enter on a title that is empty or
    only spaces, and Enter on the title as it was, change nothing and save nothing; on a task list
    that shows no task, i does nothing. On the due date of the detail i opens the row holding the
    day, YYYY-MM-DD: Enter saves the day typed, the row emptied takes the date away, and a text that
    is no day is said in one line and saves nothing. On the notes i gives them to the editor while
    the app is suspended and saves what it saved; an editor that cannot edit is said in one line and
    changes nothing. > and <, with the focus on the tasks, make the selected task the last subtask
    of the top-level task above it, or a subtask a top-level task below its former parent, and save
    the change at once; the task stays selected, and a first task, a task with subtasks, a subtask
    for > and a top-level task for < change nothing and save nothing. d pressed twice, with the
    focus on the tasks, deletes the selected task with its subtasks and saves the change at once;
    the selection goes to the task that took its row, or to the last one. With the focus on the task
    lists dd deletes the selected task list the same way when it holds no task; when it holds
    tasks, the tasks not shown too, the row at the bottom asks once, y deletes it with its tasks and
    any other key, Esc included, keeps it and does nothing else. The first d shows nothing and any
    other key, Esc included, ends it and does nothing else; with the focus on the detail, on a task
    list that shows no task, in a store with no task list, and while the row at the bottom is open,
    d arms nothing. u, with the focus anywhere, takes back the last change made in this run, one
    per press, back to the store the run opened with: the store as it was before that change is
    saved whole, and the view comes back as it was then; with no change left it does nothing and
    saves nothing, and while the row at the bottom is open it types its letter. A save that fails
    leaves the order, the status, the tasks, the fields or the change not taken back as they were.
    g then x, with the focus on the tasks or on the detail, hands the first link of the selected
    task to the browser, a count typed before g the link of that number, and the line under the
    columns names the address, or says that the task has no such link, that the address is neither
    http nor https, or that it was handed to no browser; nothing is saved. g then y asks the
    terminal to copy that link, with the same count and the same refusals; the line says that the
    terminal was asked, never that the address was copied, since nothing confirms it, and no program
    is started. As after a first d, any other key after g ends it and does nothing else, but the l
    of a pull and the p of a push; with the focus on the task lists any other key after g acts as it
    does alone.
    g then l, with the focus anywhere, pulls from Google beside the view, one pull at a time: the
    line under the columns says that Google is being read, moving goes on, and a key that changes
    the store, or shows the conflicts, is not done and the line says so. The end of the pull is
    said there too; where the pull gives a store, it is drawn with the same task list, task, field
    and scroll where they are still there, and u takes back no change made before a store that
    differs. q leaves at once, whatever Google answers later. l alone moves the focus.
    g then p, with the focus anywhere, lists the changes made here in a panel over the view and asks
    once: y sends them, j, k, Ctrl+d and Ctrl+u scroll the list, and any other key closes it and
    sends nothing. With nothing to ask, as with no login, no change or a conflict that waits, the
    line under the columns says why. The changes are sent beside the view as a pull runs, one of the
    two at a time; the end is said and drawn as that of a pull, and where none was sent u takes back
    what it did before. q meanwhile leaves once all are sent, and a push that stops keeps the view
    open, since one cut in the middle could make a task at Google that the store does not know.
    ? opens, with the focus anywhere, a panel over the view that lists every key with what it does:
    ?, Esc and q close it, and the view comes back as it was, with its selections and its focus; no
    other key acts on the view behind it, but ctrl+q still leaves the app. The keys of the panel are
    in `punchlist.keys`. ? types its letter while the row at the bottom is open, and, as any other
    key, is used up after a first d and by the question of dd. c opens the same way, while a
    conflict waits, the panel of the conflicts between the store and the reading of Google a pull
    kept, one at a time with both versions. There m keeps the version of this machine for the one
    shown and t takes the version of Google, saved at once as any change of the run: the conflict
    leaves the panel, and with the last one settled the other changes of Google are taken from the
    reading in the same save and the panel closes. u there takes back the last choice made since
    the panel was opened, and u in the view takes it back too; a choice that cannot be saved closes
    the panel and is said in the line under the columns. The reading is left where it is. c, Esc
    and q close the panel, and with no conflict that waits c does nothing.
    Under the columns one line says which sync is set up and how many conflicts wait, counted again
    after each change, that the change could not be saved, or why a field was not edited; the row at
    the bottom stands under it while it is typed.
    """

    CSS = """
    #frame {
        height: 1fr; border: round $panel;
        border-title-align: left; border-subtitle-align: left;
    }
    .column { width: 1fr; height: 100%; padding: 0 1; }
    #tasks, #detail { width: 2fr; border-left: solid $panel; }
    #sync { height: 1; padding: 0 1; }
    #title { dock: bottom; height: 1; border: none; padding: 0 1; display: none; }
    #ask { dock: bottom; height: 1; padding: 0 1; display: none; }
    """

    # Textual's command palette is off: ctrl+p is bound to nothing in the view, see the readme.
    ENABLE_COMMAND_PALETTE: ClassVar[bool] = False

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("j", "down", "Down", priority=True),
        Binding("k", "up", "Up", priority=True),
        Binding("J", "move_down", "Move down", priority=True),
        Binding("K", "move_up", "Move up", priority=True),
        Binding("x", "mark_done", "Done", priority=True),
        Binding("o", "add_below", "Add below", priority=True),
        Binding("O", "add_above", "Add above", priority=True),
        Binding("i", "edit", "Edit", priority=True),
        Binding("greater_than_sign", "indent", "Make subtask", priority=True),
        Binding("less_than_sign", "outdent", "Make top-level", priority=True),
        Binding("d", "delete", "Delete", priority=True),
        Binding("u", "undo", "Undo", priority=True),
        Binding("g", "goto", "Link, pull or push", show=False, priority=True),
        Binding("h", "left", "Left", priority=True),
        Binding("l", "right", "Right", priority=True),
        Binding("enter", "enter", "Edit or right", show=False, priority=True),
        Binding("q", "quit", "Quit"),
        Binding("question_mark", "help", "Keys", priority=True),
        Binding("c", "conflicts", "Conflicts", show=False, priority=True),
        Binding("ctrl+d", "scroll_half_down", "Half down", show=False, priority=True),
        Binding("ctrl+u", "scroll_half_up", "Half up", show=False, priority=True),
        Binding("ctrl+e", "scroll_row_down", "Row down", show=False, priority=True),
        Binding("ctrl+y", "scroll_row_up", "Row up", show=False, priority=True),
    ]

    class PullEnded(Message):
        """The end of the pull, sent by the thread it ran in."""

        def __init__(self, synced: Synced) -> None:
            super().__init__()
            self.synced = synced

    class PushEnded(Message):
        """The end of the push, sent by the thread it ran in."""

        def __init__(self, synced: Synced) -> None:
            super().__init__()
            self.synced = synced

    def __init__(
        self,
        store: Store,
        sync: Sync,
        save: SaveStore,
        new_id: NewId,
        edit_notes: EditText = no_editor,
        after_done: AfterDone = AfterDone.STAY,
        refusal_of_editor: RefusalOfEditor = no_refusal,
        show_completed: bool = True,
        reading: Store | None = None,
        at_ready: AtReady = nothing_at_ready,
        open_link: OpenLink = no_browser,
        pull: RunSync = no_sync,
        ask_push: AskPush = no_push_question,
        push: RunPush = no_push,
    ) -> None:
        super().__init__()
        self._pull = pull
        self._ask_push = ask_push
        self._push = push
        self._under_way: _UnderWay | None = None
        self._leaving = False
        self._at_ready = at_ready
        self._store = store
        self._sync = sync
        self._reading = reading
        self._save = save
        self._new_id = new_id
        self._edit_notes = edit_notes
        self._refusal_of_editor = refusal_of_editor
        self._after_done = after_done
        self._view = View(show_completed=show_completed)
        self._below = True
        self._editing: DetailField | None = None
        self._opened = self._view
        self._armed = False
        self._asking = False
        self._open_link = open_link
        self._going = False
        self._on_a_task = False
        self._count = 0
        self._past: Past = ()

    def on_ready(self) -> None:
        """Do what is asked for once the first frame is shown."""
        self._at_ready()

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
                    selected_at=_selected_at(self._view, self._store, column),
                    top=_top_set(self._view, column),
                    id=column.value,
                    classes=_classes(self._view, column),
                )
        yield SyncLine(self._standing_line(), id="sync", markup=False)
        yield Static("", id="ask", markup=False)
        yield TitleRow()

    def _standing_line(self) -> str:
        """The line under the columns while nothing else is said there: the sync that is set up
        and, while conflicts wait, how many and the key that shows them."""
        waiting = waiting_line(len(waiting_conflicts(self._store, self._reading)))
        return " ".join(part for part in (sync_line(self._sync), waiting) if part)

    def _title(self, frame: Horizontal) -> None:
        """Put the titles of the view on the edges of the frame, whole; the frame cuts them.

        A title is plain text, so square brackets stay whole, and an empty one leaves its edge bare.
        """
        edges = frame_titles(self._view, self._store)
        frame.border_title = Content(edges.top) if edges.top else None
        frame.border_subtitle = Content(edges.bottom) if edges.bottom else None

    @property
    def _behind(self) -> Screen[object]:
        """The screen of the view, the first of the stack, which a panel may stand in front of."""
        return self.screen_stack[0]

    def _move(self, view: View, *, scrolled: bool = False) -> None:
        """Keep the view and draw it: titles, rows, the highlight, and `focused` on the focus.

        Any key but a scroll key draws the detail from the field selected, so the top a scroll
        key set is dropped unless the view is `scrolled`. A choice made in the panel of the
        conflicts draws the view behind it.
        """
        view = view if scrolled else replace(view, detail_top=None)
        self._view = view
        self._title(self._behind.query_one("#frame", Horizontal))
        for column in Column:
            widget = self._behind.query_one(f"#{column.value}", ColumnText)
            widget.show(
                _rows_at(view, self._store, column),
                _highlighted(view, column),
                selected=selected_row(view, column),
                selected_at=_selected_at(view, self._store, column),
                top=_top_set(view, column),
            )
            widget.set_class(column is view.focus, "focused")

    def _arrange(
        self, move: Callable[[View, Store, SaveStore], Arrangement], *, recorded: bool = True
    ) -> bool:
        """Keep the arrangement the move gives and draw it; a save that fails is said in a line.

        A change that gave another store is added to the past, which u takes back, unless the move
        is itself one taken back (`recorded` false). Whether the arrangement was kept is returned.
        """
        before = Arrangement(self._view, self._store)
        try:
            arranged = move(self._view, self._store, self._save)
        except (OSError, StoreError) as error:
            self._say(unsaved_line(error))
            return False
        if recorded:
            self._past = recorded_change(self._past, before, arranged)
        self._store = arranged.store
        self._move(arranged.view)
        self._say(self._standing_line())
        return True

    async def on_event(self, event: events.Event) -> None:
        """Use up the key that follows a first d or a g, the key that answers a question and the
        digits of a count.

        A key is read here before any binding or widget sees it, so j moves nothing, l and h move
        no focus, Esc closes nothing, and the next key acts as always. The second d is let through
        after a first. The answer to the question that dd asks about a task list is y, which
        deletes the task list; any other key, Esc and d included, closes the question and keeps it,
        and does nothing else. After a g, l pulls and p asks about a push; on a task x opens the
        link, y asks for its copy and any other key does nothing, x being read here, so it marks
        nothing done, and elsewhere any other key acts as it does alone. A count lasts until the
        next key that is no digit and is read by g then x and g then y alone. While a pull or a push
        waits for Google, a key that changes the store is used up too, and the line under the
        columns says that it was not done.
        """
        if isinstance(event, events.Key) and not event.is_forwarded:
            if self._asking:
                self._asking = False
                self.query_one("#ask", Static).display = False
                if event.key == "y":
                    self._arrange(deleted_list)
                return
            if self._armed and event.key != "d":
                self._armed = False
                return
            if self._going:
                self._going = False
                number, self._count = self._count, 0
                if event.key == "l":
                    self._start_pull()
                    return
                if event.key == "p":
                    self._question_push()
                    return
                if self._on_a_task:
                    if event.key == "x":
                        self._open(number or 1)
                    elif event.key == "y":
                        self._copy(number or 1)
                    return
            if event.key in _DIGITS and self._reads_count():
                self._count = (self._count * 10 + int(event.key)) % _COUNT_LIMIT
                return
            if event.key != "g":
                self._count = 0
            waits = self._under_way
            if waits is not None and self._reads_count() and self._changes(event.key):
                self._say(waits.not_done)
                return
        await super().on_event(event)

    def _reads_count(self) -> bool:
        """Whether a digit is one of a count: no panel is over the view and no row takes text."""
        return len(self.screen_stack) == 1 and not self.query_one(TitleRow).is_open

    def _changes(self, key: str) -> bool:
        """Whether the key changes the store, or opens what does, where the focus is now."""
        return key in _CHANGING_KEYS or (key == "enter" and enter_edits(self._view))

    def action_goto(self) -> None:
        """Wait for the key after g: the l that pulls, the p that pushes and, with the focus on the
        tasks or on the detail of a task, the x that opens a link or the y that copies it."""
        self._going = True
        self._on_a_task = link_to_open(self._view, self._store, 1) is not None

    def _start_pull(self) -> None:
        """Pull beside the view and say so.

        The thread ends with the process, so q waits for no answer. The store file is replaced
        whole or not at all, so it is whole then too.
        """
        self._start(
            _UnderWay(_PULLING_LINE, _NOT_DONE_LINE, self.PullEnded, unpulled_line, holds_q=False),
            self._pull,
        )

    def _question_push(self) -> None:
        """List the changes a push would send and ask, or say why there is nothing to ask: while
        a sync waits for Google, what it does, and while conflicts wait, how many."""
        if self._under_way is not None:
            self._say(self._under_way.line)
            return
        asked = self._ask_push(self._store)
        if isinstance(asked, str):
            self._say(asked)
            return
        waiting = waiting_line(len(waiting_conflicts(self._store, self._reading)))
        if waiting:
            self._say(f"Nothing pushed. {waiting}")
            return
        self.push_screen(PushScreen(asked), partial(self._start_push, asked, self._store))

    def _start_push(self, asked: PushQuestion, shown: Store, agreed: bool | None) -> None:
        """Send the changes of the store shown beside the view once y agreed to them; with any
        other answer do nothing."""
        if not agreed:
            return
        self._start(
            _UnderWay(
                sending_line(asked),
                _NOT_DONE_SENDING_LINE,
                self.PushEnded,
                unpushed_line,
                holds_q=True,
            ),
            partial(self._push, shown),
        )

    def _start(self, sync: _UnderWay, run: RunSync) -> None:
        """Run the sync in a thread of its own and say so; while one waits for Google, start no
        other and say that one again. The process does not end before the thread of a push."""
        if self._under_way is not None:
            self._say(self._under_way.line)
            return
        self._under_way = sync
        self._say(sync.line)
        threading.Thread(target=self._run_beside, args=(sync, run), daemon=not sync.holds_q).start()

    def _run_beside(self, sync: _UnderWay, run: RunSync) -> None:
        """Run the sync and send its end to the view; it runs in the thread of the sync.

        Any error becomes the line of the end: with none sent, the keys that change the store
        would wait for good.
        """
        try:
            synced = run()
        except Exception as error:
            synced = Synced(sync.failed(error))
        self.post_message(sync.ended(synced))

    async def action_quit(self) -> None:
        """Leave punch; while changes are sent, leave once they all are, and say so."""
        if self._under_way is not None and self._under_way.holds_q:
            self._leaving = True
            self._say(_LEAVING_LINE)
            return
        await super().action_quit()

    def on_view_app_pull_ended(self, event: PullEnded) -> None:
        """Say the end of the pull and draw the store it gives."""
        self._ended(event.synced, followed_view)

    def on_view_app_push_ended(self, event: PushEnded) -> None:
        """Say the end of the push and draw the store it gives, or leave where q was pressed
        meanwhile and nothing is left to send."""
        self._ended(event.synced, pushed_view)
        leaving, self._leaving = self._leaving, False
        store = event.synced.store
        if leaving and store is not None and not local_changes(store):
            self.exit()

    def _ended(self, synced: Synced, follow: Callable[[View, Store, Store], View]) -> None:
        """Say the end of a sync and draw the store it gives, if any, with what was selected.

        A store that differs drops the changes u takes back: each holds the store as it was before
        the sync, which saved over the one it left would lose what came from Google, or the ids
        Google gave what was sent, so the next push would make it twice. An end that comes while
        the app closes finds no column to draw in and is dropped.
        """
        if not self.is_running:
            return
        self._under_way = None
        before, waiting = self._store, ""
        if synced.store is not None:
            if synced.store != before:
                self._past = ()
            self._store, self._reading = synced.store, synced.reading
            self._sync = Sync.GOOGLE_TASKS
            self._move(follow(self._view, before, synced.store), scrolled=True)
            waiting = waiting_line(len(waiting_conflicts(self._store, self._reading)))
        self._say(" ".join(part for part in (synced.line, waiting) if part))

    def _open(self, number: int) -> None:
        """Hand the link of that number of the selected task to the browser, and say under the
        columns what was done; nothing is saved."""
        match link_to_open(self._view, self._store, number):
            case LinkToOpen(address):
                opened = self._open_link(address)
                self._say(opened_line(address) if opened else unopened_line(address))
            case str() as line:
                self._say(line)
            case None:
                return

    def _copy(self, number: int) -> None:
        """Ask the terminal to copy the link of that number of the selected task, and say under
        the columns what was done; nothing is saved."""
        match link_to_open(self._view, self._store, number, refused="Not copied"):
            case LinkToOpen(address):
                self.copy_to_clipboard(address)
                self._say(asked_line(address))
            case str() as line:
                self._say(line)
            case None:
                return

    def action_help(self) -> None:
        """Open the panel of the keys over the view."""
        self.push_screen(KeysScreen())

    def action_conflicts(self) -> None:
        """Open the panel of the conflicts over the view; with none that waits, do nothing."""
        panel = conflict_panel_of(self._store, self._reading)
        if panel is not None:
            self.push_screen(ConflictsScreen(panel, self._choose, self._take_back))

    def _choose(self, panel: ConflictPanel, side: Side) -> ConflictPanel | None:
        """Choose the version of the side for the conflict the panel shows, saved at once as any
        change, and give the panel after it, None where it closes."""
        before = self._store
        arranged = self._arrange(
            lambda view, store, save: chosen_version(
                view, store, save, self._reading, panel.selected, side
            )
        )
        if not arranged:
            return None
        if self._store == before:
            return panel
        return panel_after_choice(panel, conflict_panel_of(self._store, self._reading))

    def _take_back(self, panel: ConflictPanel) -> ConflictPanel | None:
        """Take back the last choice made in the panel, the last change of the run, and give the
        panel as it stood before it, None where that could not be saved."""
        if panel.before is None:
            return panel
        return panel.before if self._undo() else None

    def action_down(self) -> None:
        """Move the selection of the focused column down, or select the next field of the detail."""
        self._move(moved_down_view(self._view, self._store))

    def action_up(self) -> None:
        """Move the selection of the focused column up, or select the field of the detail before."""
        self._move(moved_up_view(self._view, self._store))

    def _scroll(self, scroll: Scroll) -> None:
        """Scroll the detail, with the focus on it, from the first row it shows now; elsewhere,
        or where its rows fit the column, nothing changes."""
        detail = self.query_one("#detail", ColumnText)
        size = (detail.content_size.width, detail.content_size.height)
        self._move(scrolled_view(self._view, self._store, size, detail.top, scroll), scrolled=True)

    def action_scroll_half_down(self) -> None:
        """Scroll the detail down by half its height."""
        self._scroll(Scroll.HALF_DOWN)

    def action_scroll_half_up(self) -> None:
        """Scroll the detail up by half its height."""
        self._scroll(Scroll.HALF_UP)

    def action_scroll_row_down(self) -> None:
        """Scroll the detail down by one row."""
        self._scroll(Scroll.ROW_DOWN)

    def action_scroll_row_up(self) -> None:
        """Scroll the detail up by one row."""
        self._scroll(Scroll.ROW_UP)

    def action_move_down(self) -> None:
        """Move the selected task list or task one place down, saved at once."""
        self._arrange(move_selected_down)

    def action_move_up(self) -> None:
        """Move the selected task list or task one place up, saved at once."""
        self._arrange(move_selected_up)

    def action_indent(self) -> None:
        """Make the selected task the last subtask of the top-level task above it, saved at once."""
        self._arrange(indent_selected_task)

    def action_outdent(self) -> None:
        """Make the selected subtask a top-level task below its former parent, saved at once."""
        self._arrange(outdent_selected_task)

    def action_mark_done(self) -> None:
        """Mark the selected task done, or open again, saved at once; a no-op off the tasks."""
        self._arrange(partial(toggle_selected_task, after_done=self._after_done))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """Whether a key of the view acts: while the row of the title is open or a panel is over
        the view, the keys bound with priority do not.

        Every key of the view but q is a priority binding of the app: it is acted on as it is read,
        before the next key of the same write is read, so a key sent with o meets the row that o
        opened. q is not: it quits after the first frame is drawn. While the row is open the keys
        fall through to it and type their letters; a panel over the view takes its own keys, and q
        and the keys Textual binds act as before.
        """
        if len(self.screen_stack) > 1 and action in _priority_actions(self.BINDINGS):
            return False
        row = next(iter(self.query(TitleRow)), None)
        return not (row is not None and row.is_open and action in _VIEW_ACTIONS)

    def action_delete(self) -> None:
        """Arm the deletion with a first d where it deletes a task or a task list; a second d
        deletes the task, or the task list that holds no task, saved, or asks about the one that
        holds tasks."""
        if self._armed:
            self._armed = False
            self._delete()
            return
        self._armed = deletes_task(self._view, self._store) or deletes_list(self._view, self._store)

    def _delete(self) -> None:
        """Delete the selected task or a task list with no task, or ask about one that has some."""
        if not deletes_list(self._view, self._store):
            self._arrange(deleted_task)
            return
        question = list_deletion_question(self._view, self._store)
        if question is None:
            self._arrange(deleted_list)
            return
        self._asking = True
        ask = self.query_one("#ask", Static)
        ask.update(question)
        ask.display = True

    def action_undo(self) -> None:
        """Take back the last change made in this run, saved at once; with none left, do nothing."""
        self._undo()

    def _undo(self) -> bool:
        """Take back the last change of the run, saved at once; whether the save went through."""
        past = self._past
        undone = self._arrange(
            lambda view, store, save: undone_change(view, store, save, past), recorded=False
        )
        if undone:
            self._past = without_last_change(past)
        return undone

    def _open_title(self, *, below: bool) -> None:
        """Open the row at the bottom for the title of a task, or with the focus on the task lists
        of a task list, added below or above the selected one."""
        lists = opens_list_title_row(self._view, self._store)
        if not lists and not opens_title_row(self._view, self._store):
            return
        self._below = below
        self._editing = None
        self._opened = self._view
        self.query_one(TitleRow).open(hint=_LIST_HINT if lists else _TITLE_HINT)

    def action_add_below(self) -> None:
        """Open the row for the title of a task, or task list, to add below the selected one."""
        self._open_title(below=True)

    def action_add_above(self) -> None:
        """Open the row for the title of a task, or task list, to add above the selected one."""
        self._open_title(below=False)

    def action_edit(self) -> None:
        """Edit what i edits: a title, or the field of the detail selected, on the row or in the
        editor; where there is nothing to edit, do nothing."""
        edit = field_to_edit(self._view, self._store)
        if edit is None:
            return
        self._opened = self._view
        match edit.field:
            case DetailField.TITLE:
                self._editing = DetailField.TITLE
                self.query_one(TitleRow).open(edit.text, _EDIT_HINT)
            case DetailField.DUE:
                self._editing = DetailField.DUE
                self.query_one(TitleRow).open(edit.text, _DUE_HINT)
            case DetailField.NOTES:
                self._edited_in_editor(edit.text)
            case _:
                assert_never(edit.field)

    def action_enter(self) -> None:
        """Edit the field selected with the focus on the detail; elsewhere move the focus right."""
        if enter_edits(self._view):
            self.action_edit()
            return
        self.action_right()

    def _say(self, line: str) -> None:
        """Show one line under the columns, until the next change."""
        self._behind.query_one("#sync", Static).update(line)

    def _edited_in_editor(self, notes: str) -> None:
        """Give the notes to the editor and save what it saved, against the view it opened on.

        An editor that cannot be started is said in one line before the app is suspended, so the
        terminal is not given away for it, and the notes change nothing. Otherwise the app is
        suspended while the editor holds the terminal and drawn again after; under the test driver,
        which has no terminal to give, the editor is called as it is. An editor that ends with an
        error is said in one line and changes nothing.
        """
        refusal = self._refusal_of_editor()
        if refusal is not None:
            self._say(refusal)
            return
        opened = self._view
        suspended = nullcontext() if self.is_headless else self.suspend()
        with suspended:
            edited = self._notes_of_editor(notes)
        if isinstance(edited, EditorError):
            self._say(str(edited))
            return
        self._arrange(lambda view, store, save: edited_notes(opened, store, save, edited))

    def _notes_of_editor(self, notes: str) -> str | EditorError:
        """The notes the editor saved, or the error that says why it could not edit them.

        The error is given back, never raised, as the suspension of Textual gives the terminal
        back only when its body ends without one.
        """
        try:
            return self._edit_notes(notes)
        except EditorError as error:
            return error

    def on_title_row_typed(self, event: TitleRow.Typed) -> None:
        """Save what the row typed at once, against the view the row was opened on.

        o or O add a task below or above the task then selected, or with the focus on the task lists
        a task list below or above the task list then selected; i, or Enter in the detail, give
        the title to the task or task list then selected, or the due date typed to the task. A due
        date that is no day is said in one line and saves nothing.
        """
        opened = self._opened
        match self._editing:
            case None if opened.focus is Column.LISTS:
                self._arrange(
                    lambda view, store, save: added_list(
                        opened, store, save, self._new_id, event.text, below=self._below
                    )
                )
            case None:
                self._arrange(
                    lambda view, store, save: added_task(
                        opened, store, save, self._new_id, event.text, below=self._below
                    )
                )
            case DetailField.TITLE:
                self._arrange(
                    lambda view, store, save: edited_title(opened, store, save, event.text)
                )
            case DetailField.DUE:
                self._typed_due(opened, event.text)
            case DetailField.NOTES:
                return
            case _:
                assert_never(self._editing)

    def _typed_due(self, opened: View, typed: str) -> None:
        """Save the due date typed against the view opened; one that is no day is said in a line."""
        try:
            due = due_from_typed(typed)
        except DueError as error:
            self._say(str(error))
            return
        self._arrange(lambda view, store, save: edited_due(opened, store, save, due))

    def action_right(self) -> None:
        """Move the focus one column to the right."""
        self._move(moved_right_view(self._view, self._store))

    def action_left(self) -> None:
        """Move the focus one column to the left."""
        self._move(moved_left_view(self._view, self._store))


def show_view(
    store: Store,
    sync: Sync,
    save: SaveStore,
    new_id: NewId,
    edit_notes: EditText = no_editor,
    after_done: AfterDone = AfterDone.STAY,
    refusal_of_editor: RefusalOfEditor = no_refusal,
    show_completed: bool = True,
    load_reading: LoadReading = no_reading,
    open_link: OpenLink = no_browser,
    pull: RunSync = no_sync,
    ask_push: AskPush = no_push_question,
    push: RunPush = no_push,
) -> None:
    """Run the app over the store and the sync set up until the user leaves it.

    `save` is given the whole store each time the order of the task lists or of the tasks, the
    status of a task, the title of a task or task list, the notes or the due date of a task, the
    parent of a task, or the tasks of a task list, changes, a task deleted included, a task list
    added or deleted, a version is chosen for a conflict, and the store as it was before each change
    taken back with u; `new_id` names each task and each task list added, and `edit_notes` is given
    the notes to edit and gives back what the editor saved; `after_done` says whether the selection
    stays on its row after x or goes with the task; `refusal_of_editor` gives the line that says why
    the editor cannot be started, None when it can, asked before the terminal is given to the
    editor; `show_completed` says whether the completed tasks are shown, those Google marks hidden
    included; `load_reading` gives the reading of Google a pull that met a conflict kept, read once
    as the view opens, against which the conflicts that wait are counted, shown and settled;
    `open_link` hands the address of a link to a browser and says whether it was handed over;
    `pull` pulls from Google, in a thread of its own, and gives its end to say and draw; `ask_push`
    gives the changes a push lists before it asks, or the line that says why there is none to ask,
    and `push` sends those of the store listed, run and ended as `pull` is.

    Once the first frame is shown, the objects alive are collected once and frozen
    (`freeze_the_start`), so no later full collection stalls a key.
    """
    ViewApp(
        store,
        sync,
        save,
        new_id,
        edit_notes,
        after_done,
        refusal_of_editor=refusal_of_editor,
        show_completed=show_completed,
        reading=load_reading(),
        at_ready=freeze_the_start,
        open_link=open_link,
        pull=pull,
        ask_push=ask_push,
        push=push,
    ).run()
