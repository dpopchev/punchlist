"""The README says which key copies the link of a task, what the row then claims and what tmux
needs.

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
        "`g` then `y` copies the link of the selected task to the clipboard",
        "`2gy` copies the second",
        "`punch` asks the terminal to copy the whole address, however long",
        "a link of Google that is neither `http` nor `https` copy nothing",
        "`Asked the terminal to copy`",
        "cannot say whether the terminal did",
        "The terminal must accept such requests",
        "Inside tmux the request is dropped by the default setting",
        "`set -g set-clipboard on`",
    ],
)
def test_the_readme_says_it(words: str) -> None:
    assert words in _README
