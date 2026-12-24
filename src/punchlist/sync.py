"""The sync of punchlist -- whether one is set up, and the line the view says about it."""

from enum import Enum
from typing import assert_never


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
