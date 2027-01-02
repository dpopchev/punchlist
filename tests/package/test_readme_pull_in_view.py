"""The README says how the view pulls, what waits meanwhile and what the line then says.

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
        "`g` then `l`, with the focus on any column, pulls from Google as `punch pull` does",
        "`l` alone moves the focus as before",
        "`Google is being read: moving goes on, no change is taken until it answers.`",
        "`Not done: Google is being read. Press the key again once the pull has ended.`",
        "the key is not kept, so press it again",
        "`Nothing new at Google; 9 changes made on this machine are kept.`",
        "`Nothing pulled. 3 conflicts with Google wait: c shows them.`",
        "`Nothing pulled, the store is as it was:` and the cause",
        "`Nothing pulled, 1 change here would be lost: q, then punch pull --force.`",
        "`The store was changed by another punch meanwhile, nothing pulled: gl again.`",
        "`u` takes back no change made before a pull that changed the store",
        "The view reaches the network only when `g` then `l` asks for a pull, or `y` agrees to the "
        "push that `g` then `p` asks about.",
        "any other key after `g`, but the `l` of a pull and the `p` of a push, ends it and does "
        "nothing else",
    ],
)
def test_the_readme_says_it(words: str) -> None:
    assert words in _README


def test_the_readme_no_longer_says_the_view_reaches_no_network() -> None:
    assert "The view reaches no network." not in _README
