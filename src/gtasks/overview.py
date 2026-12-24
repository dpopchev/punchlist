"""The overview of gtasks -- the full-screen display of the task lists of the store."""

from collections.abc import Callable
from dataclasses import dataclass

from gtasks.console import Out
from gtasks.store import Store, StoreError

NOTHING_PULLED = "Nothing is pulled yet. Run gtasks pull to store your task lists."
STORE_NOT_READ = (
    "The store could not be read: it holds no store. Run gtasks pull to write it again."
)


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


# Loads the store.
Load = Callable[[], Store]

# Opens the view of the store until the user leaves it.
Show = Callable[[Store], object]


def run(load: Load, *, show: Show, out: Out) -> int:
    """Open the view of the store and return 0; say nothing is pulled and return 1 when empty."""
    try:
        store = load()
    except StoreError:
        out(STORE_NOT_READ)
        return 1
    if store.list_count == 0:
        out(NOTHING_PULLED)
        return 1
    show(store)
    return 0
