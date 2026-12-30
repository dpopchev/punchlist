"""The docstring of the store module says which tasks a push writes the entry of the base of.

It is read, not run: the words of the docstring of the module, joined by single spaces, so a
line break of the docstring does not count. A task moved here is named beside a task sent, made
and deleted as one a push writes the entry of the base of.
"""

import pytest

from punchlist import store as store_module

pytestmark = pytest.mark.model

_DOCSTRING = " ".join((store_module.__doc__ or "").split())


def test_the_docstring_says_a_push_writes_the_entry_of_a_task_moved() -> None:
    assert "a push writes the base entry of each task it sent, made or moved" in _DOCSTRING
