"""The docstring of the store a pull builds says which functions write the base after it.

It is read, not run: the words of the docstring of the function, joined by single spaces, so a
line break of the docstring does not count. The one function named as the place an entry of the
base is written is no longer in it; the kinds of function that write an entry of the base and the
base title after a pull are.
"""

import pytest

from punchlist.store import pulled_store

pytestmark = pytest.mark.model

_DOCSTRING = " ".join((pulled_store.__doc__ or "").split())


def test_the_docstring_says_a_function_writes_an_entry_of_the_base() -> None:
    assert "write an entry of the base" in _DOCSTRING


def test_the_docstring_says_a_function_writes_the_base_title() -> None:
    assert "write the base title" in _DOCSTRING


def test_the_docstring_says_a_task_google_answered_made_moved_or_deleted_is_taken() -> None:
    assert "a task Google answered, made, moved or deleted" in _DOCSTRING


def test_the_docstring_says_a_task_list_google_made_or_renamed_is_taken() -> None:
    assert "a task list Google made or renamed" in _DOCSTRING


def test_the_docstring_names_no_one_place_for_an_entry() -> None:
    assert "one place" not in _DOCSTRING
