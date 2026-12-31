"""The README says which key opens the link of a task, what a link is and what is refused.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


@pytest.mark.parametrize(
    "words",
    [
        "`g` then `x`, as `gx` in vim, opens the link of the selected task in the browser",
        "The links of a task are the `http` and `https` addresses in its notes, then the links "
        "Google gave it",
        "`2gx` opens the second",
        "a link of Google that is neither `http` nor `https` open nothing",
    ],
)
def test_the_readme_says_it(words: str) -> None:
    assert words in _README
