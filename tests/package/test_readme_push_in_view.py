"""The README says how the view pushes, what it asks first, what waits meanwhile and what the line
then says.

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
        "`g` then `p`, with the focus on any column, lists the changes made here",
        "`p` and `P` alone, and `g` then `P`, do nothing",
        "Nothing is asked of Google before the answer",
        "y sends 3 changes, any other key sends nothing",
        "closes the list, sends nothing and leaves the view as it was",
        "`Ctrl+q` leaves the app there too, with nothing sent",
        "`j` and `k` scroll the list one row, `Ctrl+d` and `Ctrl+u` by half its height",
        "`Sending 3 changes to Google: moving goes on, no change is taken meanwhile.`",
        "`Not done: changes are being sent. Press the key again once the push has ended.`",
        "`Leaving once the changes are sent; a push that stops is said here instead.`",
        "the view leaves once all are sent, or stays and says why where some are not",
        "`Sent 3 changes to Google.`, as `punch push` says: the count of the requests",
        "`Push stopped: 1 change sent, 2 not sent, gp again:` and the cause",
        "`Push stopped: 2 changes sent, the store not written, gl first:` and the cause",
        "`Nothing to send, but the store could not be written:` and the cause",
        "`Nothing pushed: Google holds 1 change not yet pulled. Press gl first.`",
        "`Nothing pushed, the store is as it was:` and the cause",
        "`Nothing pushed: the default task list of Google cannot be deleted.`",
        "`Nothing pushed. The version of Google kept for the view could not be removed:` and the",
        "`The login is needed again: Google refused to renew it. Run punch login.`",
        "`The store was changed by another punch meanwhile, nothing pushed: gp again.`",
        "`No change since the last pull.`, `No login is stored. Run punch login first.`",
        "`The client file is missing or unusable. Run punch login to make one.`",
        "`Nothing pushed. 1 conflict with Google waits: c shows it.`",
        "`Nothing pushed: this store was never pulled. Press gl first.`",
        "`Nothing pushed: Google moves no task both done and hidden:` and its title",
        "`u` takes back no change made before a push that sent some",
        "or the last pull or push from the view that changed the store",
    ],
)
def test_the_readme_says_it(words: str) -> None:
    assert words in _README
