"""The Textual shell of the outline -- the thin screen bound to the pure functions of outline."""

from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.screen import Screen
from textual.widgets import Static

from gtasks.outline import Outline, moved_down_outline, moved_up_outline, outline_lines


def _text(outline: Outline) -> str:
    """The lines of the outline joined by a line break."""
    return "\n".join(outline_lines(outline))


class OutlineScreen(Screen[None]):
    """The tasks of one task list; j and k move the selection, h goes back, q stays the app's."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("j", "next", "Next"),
        Binding("k", "previous", "Previous"),
        Binding("h", "back", "Back"),
    ]

    def __init__(self, outline: Outline) -> None:
        super().__init__()
        self._outline = outline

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

    def action_back(self) -> None:
        """Leave the screen, which pops it."""
        self.dismiss()
