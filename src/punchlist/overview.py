"""The overview of punchlist -- the task lists of the store as the left column shows them."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import assert_never

from punchlist.console import Out
from punchlist.store import Store, StoreError, StoreFault
from punchlist.sync import Sync, make_sync

NOTHING_PULLED = "Nothing is pulled yet. Run punch pull to store your task lists."
STORE_NOT_READ = "The store could not be read: it holds no store. Run punch pull to write it again."
STORE_NOT_TEXT = (
    "The store could not be read: its file holds bytes that are no UTF-8 text. "
    "Run punch pull to write it again."
)
STORE_IS_FOLDER = (
    "The store could not be read: a folder is at its path, {path}. Remove or move the folder."
)
STORE_NOT_READABLE = (
    "The store could not be read: its file may not be read, {path}. "
    "Check the permissions of that path."
)
STORE_CANNOT_OPEN = (
    "The store could not be read: its file cannot be opened, {path}. "
    "Check what is at that path and the folders above it."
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


# Loads the store; raises StoreError for a store that cannot be read, with its cause.
Load = Callable[[], Store]

# Whether a token is stored; reads no token and sends no request.
TokenIsStored = Callable[[], bool]

# Opens the view of the store, with the sync set up, until the user leaves it.
Show = Callable[[Store, Sync], object]


def unread_store_line(error: StoreError) -> str:
    """The line that says why the store could not be read, by the cause the load gave."""
    match error.cause:
        case StoreFault.NOT_A_STORE:
            return STORE_NOT_READ
        case StoreFault.NOT_TEXT:
            return STORE_NOT_TEXT
        case StoreFault.FOLDER:
            return STORE_IS_FOLDER.format(path=error.path)
        case StoreFault.NOT_READABLE:
            return STORE_NOT_READABLE.format(path=error.path)
        case StoreFault.CANNOT_OPEN:
            return STORE_CANNOT_OPEN.format(path=error.path)
        case _:
            assert_never(error.cause)


def run(load: Load, *, token_is_stored: TokenIsStored, show: Show, out: Out) -> int:
    """Open the view of the store and return 0; otherwise say why there is none and return 1.

    A store that cannot be read gives one line by its cause and no view is shown: a file that
    holds no store, a file of bytes that are no UTF-8 text, a folder at the path, which the
    line names and asks the user to remove or move, or a file that may not be read or cannot be
    opened, whose line names the path. A store with no task list says nothing is pulled.
    """
    try:
        store = load()
    except StoreError as error:
        out(unread_store_line(error))
        return 1
    if store.list_count == 0:
        out(NOTHING_PULLED)
        return 1
    show(store, make_sync(token_is_stored()))
    return 0
