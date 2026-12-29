"""The docstring of the app of the view says that ctrl+q still leaves the app with the panel open.

It is read, not run: the words of the docstring of the class, joined by single spaces, so a line
break of the docstring does not count. The words that said no other key acts on the view behind
the panel, with no exception, are no longer in it.
"""

import pytest

from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view

_DOCSTRING = " ".join((ViewApp.__doc__ or "").split())


def test_the_docstring_says_ctrl_q_still_leaves_the_app() -> None:
    assert "no other key acts on the view behind it, but ctrl+q still leaves the app." in _DOCSTRING


def test_the_docstring_no_longer_says_no_other_key_acts_on_the_view_behind_it() -> None:
    assert "no other key acts on the view behind it." not in _DOCSTRING
