"""The overview of gtasks -- the full-screen display of the task lists of the store."""

from collections.abc import Callable
from dataclasses import dataclass

from gtasks.store import Store

NOTHING_PULLED = "Nothing is pulled yet. Run gtasks pull to store your task lists."


@dataclass(frozen=True)
class Overview:
    """The titles of the task lists, in order, and the index of the selected one."""

    titles: tuple[str, ...] = ()
    selected: int = 0


def overview_of(store: Store) -> Overview:
    """The overview of the store: its task list titles in order, the first selected."""
    return Overview(tuple(stored.task_list.title for stored in store.lists))


def select_next(overview: Overview) -> Overview:
    """The overview with the selection one title down, kept on the last title."""
    last = max(len(overview.titles) - 1, 0)
    return Overview(overview.titles, min(overview.selected + 1, last))


def select_previous(overview: Overview) -> Overview:
    """The overview with the selection one title up, kept on the first title."""
    return Overview(overview.titles, max(overview.selected - 1, 0))


def overview_lines(overview: Overview) -> list[str]:
    """One line per title: the selected one as "> " and the title, the others indented."""
    return [
        ("> " if index == overview.selected else "  ") + title
        for index, title in enumerate(overview.titles)
    ]


# Opens the view of the store until the user leaves it.
Show = Callable[[Store], object]
# Gives one line to the console.
Out = Callable[[str], object]


def run(store: Store, *, show: Show, out: Out) -> int:
    """Open the view of the store and return 0; say nothing is pulled and return 1 when empty."""
    if store.list_count == 0:
        out(NOTHING_PULLED)
        return 1
    show(store)
    return 0
