"""The status of punchlist -- the changes made on this machine since the last pull, one line each.

A line is the mark of the change, + for an added task or task list, ~ for a changed one and - for
a deleted one, the title and, in brackets, the task list of a task, or the words `task list` for
a task list itself. The lines come as `local_changes` gives the changes, the one reading of the
store that the pull counts by, so the lines are as many as the changes a pull keeps and names in
its line. The command reads the store and sends nothing: it writes no file, asks for no token and
reaches no address.
"""

from collections.abc import Callable

from punchlist.console import Out
from punchlist.overview import unread_store_line
from punchlist.store import Change, Store, StoreError, local_changes, never_pulled

NO_CHANGE = "No change since the last pull."
NEVER_PULLED = "Nothing to compare with: no pull is recorded in this store."
_UNTITLED = "(no title)"
_OF_A_LIST = "task list"

# Loads the store; raises StoreError for a store that cannot be read, with its cause.
Load = Callable[[], Store]


def _on_one_line(title: str) -> str:
    """The title on one line, as it is whatever its line breaks, `(no title)` for an empty one."""
    return " ".join(title.splitlines()) or _UNTITLED


def change_line(change: Change) -> str:
    """The line of one change: its mark, its title and its task list in brackets.

    A title is never cut or wrapped, so a long one is the whole line and a title with a line break
    is on one line; the change of a task list names `task list` in the brackets.
    """
    place = _OF_A_LIST if change.task_list is None else _on_one_line(change.task_list)
    return f"{change.mark} {_on_one_line(change.title)} ({place})"


def status_lines(store: Store) -> list[str]:
    """The lines `punch status` prints for the store.

    A store that holds no pull has nothing to be compared with and gives one line that says so;
    a pulled one with no change gives one line that says that; else one line per change.
    """
    if never_pulled(store):
        return [NEVER_PULLED]
    changes = local_changes(store)
    if not changes:
        return [NO_CHANGE]
    return [change_line(change) for change in changes]


def run(load: Load, *, out: Out) -> int:
    """Print the changes of the store since the last pull and return 0; return 1 for a store
    that cannot be read, with the one line of its cause.

    It is given no way to save and none to send, so it changes no byte of the store and reaches no
    address; a missing store file is the empty store, which holds no pull, and is not written.
    """
    try:
        store = load()
    except StoreError as error:
        out(unread_store_line(error))
        return 1
    for line in status_lines(store):
        out(line)
    return 0
