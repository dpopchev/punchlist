"""The docstring of the removal of a task list in the store says what a pull does with it.

It is read, not run: the words of the docstring of the function, joined by single spaces, so a
line break of the docstring does not count. The guard of the pull is no longer the reason a task
list removed is kept; the words that say what punch status, a pull that merges and a push do with
it are.
"""

import pytest

from punchlist.store import with_removed_list

pytestmark = pytest.mark.model

_DOCSTRING = " ".join((with_removed_list.__doc__ or "").split())


def test_the_docstring_says_punch_status_lists_a_task_list_removed() -> None:
    assert "punch status lists it" in _DOCSTRING


def test_the_docstring_says_a_pull_that_merges_keeps_it_removed() -> None:
    assert "a pull that merges keeps it removed while Google holds it" in _DOCSTRING


def test_the_docstring_says_it_is_kept_as_the_store_keeps_it() -> None:
    assert "while Google holds it as the store keeps it" in _DOCSTRING


def test_the_docstring_says_a_push_deletes_it_at_google() -> None:
    assert "a push deletes it at Google" in _DOCSTRING


def test_the_docstring_no_longer_says_the_guard_of_the_pull_counts_it() -> None:
    assert "so the guard of the pull counts it" not in _DOCSTRING
