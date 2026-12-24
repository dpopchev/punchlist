"""The Textual shell of the outline -- the thin screen bound to the pure functions of outline."""

from collections.abc import Sequence
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.screen import Screen
from textual.widgets import Static

from punchlist.detail_screen import DetailScreen
from punchlist.outline import (
    Outline,
    moved_down_outline,
    moved_up_outline,
    outline_lines,
    selected_task,
)
from punchlist.task import Task


def _text(outline: Outline) -> str:
    """The lines of the outline joined by a line break."""
    return "\n".join(outline_lines(outline))


class OutlineScreen(Screen[None]):
    """The tasks of one task list; j and k move the selection, h goes back, q stays the app's."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("j", "next", "Next"),
        Binding("k", "previous", "Previous"),
        Binding("enter", "open", "Open"),
        Binding("h", "back", "Back"),
    ]

    def __init__(self, outline: Outline, tasks: Sequence[Task]) -> None:
        super().__init__()
        self._outline = outline
        self._tasks = tuple(tasks)

    def compose(self) -> ComposeResult:
        """Yield the one Static that holds the lines; its markup is off to keep the mark [x]."""
        yield Static(_text(self._outline), id="tasks", markup=False)

    def _move(self, outline: Outline) -> None:
        """Keep the outline and show its lines."""
        self._outline = outline
        self.query_one("#tasks", Static).update(_text(outline))

    def action_next(self) -> None:
        """Select the next row."""
        self._move(moved_down_outline(self._outline))

    def action_previous(self) -> None:
        """Select the previous row."""
        self._move(moved_up_outline(self._outline))

    def action_open(self) -> None:
        """Push the detail of the selected task; nothing when no task stands there."""
        selected = selected_task(self._outline, self._tasks)
        if selected is not None:
            self.app.push_screen(DetailScreen(selected))

    def action_back(self) -> None:
        """Leave the screen, which pops it."""
        self.dismiss()
