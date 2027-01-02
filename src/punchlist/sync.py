"""The sync of punchlist -- whether one is set up, the line the view says about it, and the end of
one asked for in the view, a push with what it asks first."""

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


@dataclass(frozen=True)
class PushQuestion:
    """What a push from the view asks about before it sends: the line of each change, as `punch
    status` prints it."""

    lines: tuple[str, ...]


# Gives what a push of the store asks about, or the one line that says why there is nothing to
# ask; it reads files of this machine alone and raises nothing.
AskPush = Callable[[Store], PushQuestion | str]

# Sends the changes of the store that was shown, as `RunSync` runs: where the store file holds
# another one nothing is sent.
RunPush = Callable[[Store], Synced]


def counted_changes(count: int) -> str:
    """The count with its word, `1 change` or `N changes`, as every line of a push says it."""
    return "1 change" if count == 1 else f"{count} changes"


def question_keys(question: PushQuestion, *, scrolls: bool) -> str:
    """The line under the changes a push asks about: the key that sends them, with their count, and
    the keys that scroll them where they are more than are seen."""
    scroll = " j and k scroll," if scrolls else ""
    return f"y sends {counted_changes(len(question.lines))},{scroll} any other key sends nothing"


def sending_line(question: PushQuestion) -> str:
    """The line while the changes agreed are being sent."""
    return (
        f"Sending {counted_changes(len(question.lines))} to Google: moving goes on, no change is "
        "taken meanwhile."
    )


def unpulled_line(cause: object) -> str:
    """The line of a pull that stored nothing for the cause: the two facts first, so the row under
    the columns, which cuts a line at its end, cuts the cause alone."""
    return f"Nothing pulled, the store is as it was: {cause}."


def unpushed_line(cause: object) -> str:
    """The line of a push that sent nothing for the cause, the two facts first as in
    `unpulled_line`."""
    return f"Nothing pushed, the store is as it was: {cause}."


def no_sync() -> Synced:
    """The sync where none is given: nothing is asked and nothing changes."""
    return Synced(sync_line(Sync.LOCAL_ONLY))


def no_push_question(store: Store) -> PushQuestion | str:
    """The question of a push where none is given: the line that no sync is set up."""
    return sync_line(Sync.LOCAL_ONLY)


def no_push(store: Store) -> Synced:
    """The push where none is given: nothing is sent and nothing changes."""
    return no_sync()
