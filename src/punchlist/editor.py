"""The editor of the notes -- the program the variable EDITOR names, run on a temporary file.

The one adapter of this effect: the view is given it as a callable and never starts a program.
Nothing here logs, so the notes never reach a log.
"""

import os
import shlex
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from punchlist.text_file import read_text_file
from punchlist.view import ELLIPSIS, cut_row


class EditorError(Exception):
    """The notes could not be edited and nothing changed; its text is the one line that says why."""


# Gives the text the editor saved from the text given; raises EditorError when no editor is set,
# when it cannot be started, and when it ends with an error.
EditText = Callable[[str], str]

NO_EDITOR_LINE = "No editor is set: set the variable EDITOR to edit the notes."

# The cells of the row under the columns of a terminal 80 wide: the 80 less a cell of padding on
# each side. The words around the name and the reason of a line that cannot start an editor.
_LINE_CELLS = 78
_BEFORE_NAME = "The editor "
_BEFORE_REASON = " could not be started: "


def not_started_line(name: str, reason: str) -> str:
    """The line that says the editor `name` could not be started for `reason`, within 78 characters.

    The name is cut first, with the mark of a cut that a title too long for its column takes; the
    words around it and the reason stay whole. Only when no room is left for the name is the
    reason cut too, and the name is then shown as the mark alone.
    """
    said = f"{reason}."
    room = _LINE_CELLS - len(_BEFORE_NAME) - len(_BEFORE_REASON) - len(said)
    if room >= len(name):
        return f"{_BEFORE_NAME}{name}{_BEFORE_REASON}{said}"
    if room >= 1:
        return f"{_BEFORE_NAME}{cut_row(name, room)}{_BEFORE_REASON}{said}"
    room_for_reason = _LINE_CELLS - len(_BEFORE_NAME) - len(_BEFORE_REASON) - len(ELLIPSIS)
    return f"{_BEFORE_NAME}{ELLIPSIS}{_BEFORE_REASON}{cut_row(said, room_for_reason)}"


def no_editor(text: str) -> str:
    """The editor where none is given: it starts nothing and says that no editor is set.

    Raises EditorError with the line of NO_EDITOR_LINE, whatever the text.
    """
    raise EditorError(NO_EDITOR_LINE)


def _words(command: str) -> list[str]:
    """The program and its arguments, split as a shell splits them; raises EditorError for none."""
    try:
        words = shlex.split(command)
    except ValueError as error:
        raise EditorError(
            f"The variable EDITOR cannot be split as a shell would: {error}."
        ) from error
    if not words:
        raise EditorError(NO_EDITOR_LINE)
    return words


def editor_refusal(command: str) -> str | None:
    """The one line that says why no editor can be started from `command`, None when one can.

    It is asked before the terminal is given to the editor: no editor set, and a command that
    cannot be split as a shell splits it, are refused here. It starts nothing and reads nothing.
    """
    try:
        _words(command)
    except EditorError as error:
        return str(error)
    return None


@contextmanager
def _staged(text: str, folder: Path | None) -> Iterator[Path]:
    """A new private file in `folder`, the temporary folder when None, holding the text; it is
    removed when the block ends, whatever happens in it.

    A text that is not empty ends in a newline, as an editor writes a file.
    """
    handle, name = tempfile.mkstemp(prefix="punch-notes-", suffix=".txt", dir=folder)
    path = Path(name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as staged:
            staged.write(f"{text}\n" if text else "")
        yield path
    finally:
        path.unlink(missing_ok=True)


def _run(words: list[str], path: Path) -> None:
    """Run the editor on the file, the terminal its own; raises EditorError when it fails.

    The editor that cannot be started is named by its file name, and its line is `not_started_line`,
    so it fits the row under the columns.
    """
    try:
        ended = subprocess.run([*words, str(path)], check=False)
    except OSError as error:
        raise EditorError(
            not_started_line(Path(words[0]).name, error.strerror or str(error))
        ) from error
    if ended.returncode != 0:
        raise EditorError(
            f"The editor ended with the status {ended.returncode}: the notes are as they were."
        )


def _saved(path: Path) -> str:
    """The text the editor left in the file, one newline at its end dropped."""
    try:
        text = read_text_file(path)
    except OSError as error:
        raise EditorError(
            f"The notes the editor saved cannot be read: {error.strerror or error}."
        ) from error
    except UnicodeDecodeError as error:
        raise EditorError(
            "The notes the editor saved cannot be read: they are no UTF-8."
        ) from error
    return text.removesuffix("\n")


def edit_in_editor(command: str, text: str, *, folder: Path | None = None) -> str:
    """Give the text to the editor `command` names and return the text it saved.

    The command is split as a shell splits it, so an editor with arguments, `code --wait`, is
    run as one; the file is added as its last argument. The text goes through a new private file
    in `folder`, the temporary folder when None, that is removed whatever happens; a text that is
    not empty is written with a newline at its end, and one newline at the end of what the editor
    saved is dropped, so notes saved as they were come back as they were. Raises EditorError,
    with the one line that says why, for a command that is empty or only spaces, one that cannot
    be started, an editor that ends with a status other than 0, and a file that cannot be read
    back as text; the notes then stay as they were.
    """
    words = _words(command)
    with _staged(text, folder) as path:
        _run(words, path)
        return _saved(path)
