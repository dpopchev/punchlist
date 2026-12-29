"""The line of a save that failed says first that the store is as it was, then the cause."""

import errno

import pytest

from punchlist.view import cut_row, unsaved_line

pytestmark = pytest.mark.command

_ROW_CELLS = 78
_FIRST_WORDS = "Change not saved, the store is as it was: "
_STAGED = "/home/alex/.local/share/punchlist/store.json.tmp"


@pytest.mark.parametrize(
    ("number", "words"),
    [
        (errno.EACCES, "Permission denied"),
        (errno.EISDIR, "Is a directory"),
        (errno.EROFS, "Read-only file system"),
        (errno.ENOSPC, "No space left on device"),
    ],
)
def test_the_two_facts_and_the_words_of_the_system_show_at_80_columns(
    number: int, words: str
) -> None:
    line = unsaved_line(OSError(number, words, _STAGED))

    assert cut_row(line, _ROW_CELLS).startswith(f"{_FIRST_WORDS}[Errno {number}] {words}")
