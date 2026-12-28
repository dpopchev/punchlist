"""The docstring of the panel of the keys says how the keys of the view are kept from acting.

It is read, not run: the words that said the keys of the view are not looked up while the panel
stands over the view are no longer in the docstring of the class of the panel.
"""

import pytest

from punchlist.view_app import KeysScreen

pytestmark = pytest.mark.view


def test_the_docstring_does_not_say_the_keys_of_the_view_are_not_looked_up() -> None:
    assert "not looked up" not in (KeysScreen.__doc__ or "")
