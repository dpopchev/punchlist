"""A row of plain letters is cut by its length, with no character measured, and every row is cut
as it was when each character was measured.

The reference below is that cut, kept here whole, so the two are compared over many invented rows
at every width."""

import random
import unicodedata

import pytest

from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Column, View, column_rows, cut_row

pytestmark = pytest.mark.view

_PLAIN = "".join(chr(code) for code in range(128))  # every character of ASCII
_WIDE = "\u65e5\u672c\u8a9e\u4e88\u5b9a\u8868\U0001f642\uff21\uff22"
_COMBINING = "\u0301\u0308\u0327"
_OTHER = "\u00e9\u00e0\u00df\u00f1\u00a0\u200b\u00ad"
_MARK = "\u2026"
_WIDTHS = range(0, 101)


def _measured(char: str) -> int:
    """The cells of one character, as the reference measures it."""
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def _reference_cut(row: str, width: int) -> str:
    """The cut of a row with every character measured."""
    if sum(_measured(char) for char in row) <= width:
        return row
    kept, used = "", 0
    for char in row:
        if used + _measured(char) > width - 1:
            break
        kept, used = kept + char, used + _measured(char)
    return kept + _MARK if width > 0 else ""


def _rows(alphabet: str) -> list[str]:
    """Rows of every length from 0 to 110 of the characters given, the same at every run."""
    chosen = random.Random(alphabet)
    return ["".join(chosen.choice(alphabet) for _ in range(length)) for length in range(111)]


@pytest.mark.parametrize(
    "alphabet",
    [
        _PLAIN,
        _PLAIN + _WIDE,
        _PLAIN + _COMBINING,
        _PLAIN + _MARK,
        _PLAIN + _WIDE + _COMBINING + _OTHER + _MARK,
    ],
    ids=["plain", "wide", "combining", "with the mark", "mixed"],
)
def test_every_row_is_cut_as_with_each_character_measured(alphabet: str) -> None:
    differing = [
        (row, width)
        for row in _rows(alphabet)
        for width in _WIDTHS
        if cut_row(row, width) != _reference_cut(row, width)
    ]
    assert differing == []


def _task(number: int) -> Task:
    """An invented task of plain letters, too long for a narrow column."""
    title = f"Task number {number} of a long list"
    status = TaskStatus.NEEDS_ACTION
    return Task(f"t{number}", title, "", status, None, None, "", None, f"{number:05d}", False, ())


_STORE = Store(
    (StoredList(TaskList("l1", "Plain", ""), tuple(_task(number) for number in range(2000))),)
)


def test_a_build_of_2000_plain_rows_measures_no_character(monkeypatch: pytest.MonkeyPatch) -> None:
    measured: list[str] = []
    width_of = unicodedata.east_asian_width

    def counting(char: str) -> str:
        measured.append(char)
        return width_of(char)

    monkeypatch.setattr(unicodedata, "east_asian_width", counting)
    for column in (Column.LISTS, Column.TASKS):
        column_rows(View(), _STORE, column, 20)
    assert len(measured) == 0
