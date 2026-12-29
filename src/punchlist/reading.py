"""The reading of punchlist -- the task lists and tasks of the account as a pull that met a conflict
read them from Google, kept in a file of its own beside the store, and the conflicts that wait.

The store stays as it was after such a pull, so the version of Google is kept here, whole. No
conflict is written down: which wait is what the merge of the store with the reading finds now, so
a change made here since that pull is counted and one taken back is not. A pull that meets no
conflict and a push that sends drop the reading, since the base of the store then holds what
Google holds or more.
"""

from collections.abc import Callable
from pathlib import Path

from punchlist.store import (
    MergeConflict,
    Store,
    StoreError,
    WriteStoreText,
    merged_store,
    store_from_text,
    store_to_text,
)
from punchlist.text_file import ReadText

# Keeps the reading given in the place of the one kept before, and drops that one for None; raises
# StoreError for a reading that is no store and OSError for a file it cannot write or remove.
KeepReading = Callable[[Store | None], None]

# Gives the reading a pull kept, None when none is kept or it cannot be read.
LoadReading = Callable[[], Store | None]

# Removes the file at a path, one that is not there included; raises OSError when it cannot.
RemoveFile = Callable[[Path], None]


def reading_path(store_path: Path) -> Path:
    """The path of the reading kept beside the store at that path.

    >>> reading_path(Path("data/store.json")).as_posix()
    'data/store.google.json'
    """
    return store_path.with_name(f"{store_path.stem}.google{store_path.suffix}")


def load_reading(path: Path, *, read_text: ReadText) -> Store | None:
    """Load the reading at `path`, None where none is kept.

    A file that cannot be read or holds no store reads as none too: the reading is a copy the next
    pull makes again, so the view opens without it.
    """
    try:
        return store_from_text(read_text(path))
    except OSError, UnicodeDecodeError, StoreError:
        return None


def save_reading(
    path: Path, read: Store | None, *, write_text: WriteStoreText, remove_file: RemoveFile
) -> None:
    """Save the reading at `path` in the format of the store, or remove the file there for None.

    Raises what `write_text` and `remove_file` raise; the file is then as it was.
    """
    if read is None:
        remove_file(path)
        return
    write_text(path, store_to_text(read))


def remove_reading_file(path: Path) -> None:
    """Remove the file at the path; one that is not there is as removed."""
    path.unlink(missing_ok=True)


def no_reading() -> Store | None:
    """The reading where none is kept."""
    return None


def reading_not_kept(read: Store | None) -> None:
    """Keep nothing: the effect of a run that is given no place for a reading."""


def waiting_conflicts(held: Store, reading: Store | None) -> tuple[MergeConflict, ...]:
    """The conflicts that wait: those the merge of the store with the reading finds, in the order
    of the store, none where no reading is kept."""
    return () if reading is None else merged_store(held, reading).conflicts
