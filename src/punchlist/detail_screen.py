"""The Textual shell of the detail of one task -- the thin screen bound to detail_lines."""

from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.screen import Screen
from textual.widgets import Static

from punchlist.detail import detail_lines
from punchlist.task import Task


class DetailScreen(Screen[None]):
    """The detail of one task; h goes back, j, k and Enter do nothing, q stays the app's."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("h", "back", "Back"),
        Binding("j", "nothing", show=False),
        Binding("k", "nothing", show=False),
        Binding("enter", "nothing", show=False),
    ]

    def __init__(self, task: Task) -> None:
        super().__init__()
        self._detail = "\n".join(detail_lines(task))

    def compose(self) -> ComposeResult:
        """Yield the one Static that holds the lines; its markup is off to keep square brackets."""
        yield Static(self._detail, id="detail", markup=False)

    def action_nothing(self) -> None:
        """Take the key so that the bindings of the app below do not act behind the detail."""

    def action_back(self) -> None:
        """Leave the screen, which pops it."""
        self.dismiss()
