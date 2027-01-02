"""The sync of punchlist -- whether one is set up, the line the view says about it, and the end of
one asked for in the view."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import assert_never

from punchlist.store import Store


class Sync(Enum):
    """The sync that is set up: none, or Google Tasks."""

    LOCAL_ONLY = "local only"
    GOOGLE_TASKS = "google tasks"


def make_sync(token_stored: bool) -> Sync:
    """The sync set up: Google Tasks when a token is stored, otherwise local only."""
    return Sync.GOOGLE_TASKS if token_stored else Sync.LOCAL_ONLY


def sync_line(sync: Sync) -> str:
    """The one line that says which sync is set up; it asks for no pull and no login."""
    match sync:
        case Sync.LOCAL_ONLY:
            return "Local only: no sync is set up."
        case Sync.GOOGLE_TASKS:
            return "Sync: Google Tasks."
        case _:
            assert_never(sync)


@dataclass(frozen=True)
class Synced:
    """The end of a sync asked for in the view: the one line that says it, and the store its file
    holds then with the reading of Google kept beside it; no store where the view keeps the one it
    has."""

    line: str
    store: Store | None = None
    reading: Store | None = None


# Asks Google for a sync, saves what comes of it and gives its end; it takes as long as Google
# takes to answer, and an error it has no line for is raised.
RunSync = Callable[[], Synced]


def unpulled_line(cause: object) -> str:
    """The line of a pull that stored nothing for the cause: the two facts first, so the row under
    the columns, which cuts a line at its end, cuts the cause alone."""
    return f"Nothing pulled, the store is as it was: {cause}."


def no_sync() -> Synced:
    """The sync where none is given: nothing is asked and nothing changes."""
    return Synced(sync_line(Sync.LOCAL_ONLY))
